#!/usr/bin/env python3
"""Verify actual Git diff hunks with Unicode separators in function labels in the native history panel."""

import argparse
import hashlib
from pathlib import Path
import tempfile

from editor_vcs import EXPECTED_VERSION, ROOT, git, prepare, run

PROBE = r'''@tool
extends EditorPlugin

func _enter_tree() -> void:
    _verify.call_deferred()

func _verify() -> void:
    for frame in range(12):
        await get_tree().process_frame
    var base := EditorInterface.get_base_control()
    var native_history_found := false
    for tree: Tree in base.find_children("*", "Tree", true, false):
        if tree.get_root() == null:
            continue
        for item: TreeItem in tree.get_root().get_children():
            var info: Variant = item.get_metadata(0)
            if info is Dictionary and info.get(&"commit_title") == "Edit labelled text payloads":
                item.select(0)
                tree.item_selected.emit()
                native_history_found = true
    var panel := false
    for label: RichTextLabel in base.find_children("*", "RichTextLabel", true, false):
        var rendered := label.get_parsed_text()
        if rendered.begins_with("Commit:"):
            panel = all_files_rendered(rendered)
    var adapter := ClassDB.instantiate(&"KotlinGitStatus") as KotlinGitStatus
    var report: Dictionary = adapter.commit_history_diff(FileAccess.get_file_as_string("res://expected-commit.txt"))
    adapter.free()
    var raw: bool = report.get("ok", false) and report["files"].size() == 4
    if raw:
        for entry: Dictionary in report["files"]:
            var filename: String = entry["new_file"]
            var hunks: Array = entry["diff_hunks"]
            if filename != entry["old_file"] or hunks.size() != 1:
                raw = false
                continue
            var lines: Array = hunks[0]["diff_lines"]
            var replacements := []
            for line: Dictionary in lines:
                if line["status"] == "-":
                    replacements.append([line["old_line_no"], line["new_line_no"], line["content"]])
                elif line["status"] == "+":
                    replacements.append([line["old_line_no"], line["new_line_no"], line["content"]])
            raw = raw and replacements == [[14, -1, "    before " + filename], [-1, 14, "    after " + filename]]
    var passed := native_history_found and panel and raw and DisplayServer.get_name() == "headless"
    print("VCS_HUNK_LABELS native_history=", native_history_found, " panel=", panel, " raw=", raw,
        " file_count=", report["files"].size())
    get_tree().quit(0 if passed else 1)

func all_files_rendered(rendered: String) -> bool:
    for filename in ["next-line.txt", "line-separator.txt", "paragraph-separator.txt", "plain.txt"]:
        if "File: " + filename not in rendered or "before " + filename not in rendered or "after " + filename not in rendered:
            return false
    return true
'''


def fingerprint(paths):
    return {
        str(file): hashlib.sha256(file.read_bytes()).hexdigest()
        for path in paths
        for file in ([path] if path.is_file() else sorted(path.rglob("*")))
        if file.is_file()
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, default=ROOT / "tools/Godot.app/Contents/MacOS/Godot")
    parser.add_argument("--expected-version", default=EXPECTED_VERSION)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="godot-vcs-hunk-labels-") as scratch:
        root = Path(scratch).resolve()
        project = root / "project"
        (root / "home").mkdir()
        prepare(project, ROOT / "test-project/addons/godot-kotlin", False)
        git(project, "init", "-qb", "main")
        fixtures = {
            "next-line.txt": "Section\u0085with a next-line separator",
            "line-separator.txt": "Section\u2028with a line separator",
            "paragraph-separator.txt": "Section\u2029with a paragraph separator",
            "plain.txt": "Ordinary section",
        }
        for change in ("before", "after"):
            for filename, heading in fixtures.items():
                (project / filename).write_bytes(f"{heading}\n{'    middle\n' * 12}    {change} {filename}\n".encode())
            git(project, "add", "--", *fixtures)
            git(project, "commit", "-qm", "Base headings" if change == "before" else "Edit labelled text payloads")
        oid = git(project, "rev-parse", "HEAD").strip()
        patch = git(project, "show", "--format=", oid, "--", *fixtures)
        headers = [line for line in patch.split("\n") if line.startswith("@@ ")]
        assert len(headers) == 4 and all(any(heading in header for header in headers) for heading in fixtures.values()), headers
        (project / "addons/probe/probe.gd").write_text(PROBE)
        (project / "expected-commit.txt").write_text(oid)
        paths = [project / ".git", *(project / filename for filename in fixtures)]
        before = fingerprint(paths)
        try:
            result = run(args.engine, project, "--editor", "--disable-crash-handler", "--dap-port", "0", "--lsp-port", "0",
                         expected_version=args.expected_version)
        finally:
            assert fingerprint(paths) == before
            print("VCS_HUNK_LABELS_PRESERVATION untouched=true")
        output = result["output"]
        assert "VCS_HUNK_LABELS native_history=true panel=true raw=true file_count=4" in output
        assert "KotlinGitStatus factory: allocated=2 freed=2 live=0" in output
        assert "ERROR:" not in output


if __name__ == "__main__":
    main()
