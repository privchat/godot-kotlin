#!/usr/bin/env python3
"""Check native Git diff handling of a UTF-8 character across Godot's text-pipe byte boundary."""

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
    var expected_old := "a".repeat(65532) + "雪 before 🙂"
    var expected_new := "a".repeat(65532) + "橋 after 🙂"
    var history := false
    for tree: Tree in base.find_children("*", "Tree", true, false):
        if tree.get_root() == null:
            continue
        for item: TreeItem in tree.get_root().get_children():
            var info: Variant = item.get_metadata(0)
            if info is Dictionary and info.get(&"commit_title") == "Change wide UTF-8 source line":
                item.select(0)
                tree.item_selected.emit()
                for label: RichTextLabel in base.find_children("*", "RichTextLabel", true, false):
                    var rendered := label.get_parsed_text()
                    if "File: long.txt" in rendered:
                        history = expected_old in rendered and expected_new in rendered
    var adapter := ClassDB.instantiate(&"KotlinGitStatus") as KotlinGitStatus
    var result: Dictionary = adapter.commit_history_diff(FileAccess.get_file_as_string("res://expected-commit.txt"))
    var buffer: Dictionary = adapter.indexed_buffer_diff("res://long.txt", expected_old + "\n")
    var invalid: Dictionary = adapter.indexed_buffer_diff("res://invalid.txt", "replacement")
    var nul: Dictionary = adapter.indexed_buffer_diff("res://nul.txt", "replacement")
    var empty: Dictionary = adapter.indexed_buffer_diff("res://empty.txt", "")
    var index_exact := false
    if buffer.get("ok", false) and buffer["hunks"].size() == 1:
        var rows: Array = buffer["hunks"][0]["diff_lines"]
        index_exact = rows.size() == 2 and rows[0]["content"] == expected_new and rows[1]["content"] == expected_old
    var binary_refused: bool = not invalid.get("ok", true) and not nul.get("ok", true)
    var empty_ok: bool = empty.get("ok", false) and empty["hunks"].is_empty()
    adapter.free()
    var exact: bool = result.get("ok", false) and result["files"].size() == 2
    if exact:
        var found := false
        for file: Dictionary in result["files"]:
            if file["new_file"] != "long.txt":
                continue
            var hunks: Array = file["diff_hunks"]
            if hunks.size() == 1:
                var lines: Array = hunks[0]["diff_lines"]
                found = lines.size() == 2 and lines[0]["content"] == expected_old and lines[1]["content"] == expected_new
        exact = found
    print("VCS_LONG_UTF8 history=", history, " raw_exact=", exact, " headless=", DisplayServer.get_name() == "headless")
    print("VCS_INDEX_UTF8 exact=", index_exact, " binary_refused=", binary_refused, " empty=", empty_ok)
    get_tree().quit(0 if history and exact and index_exact and binary_refused and empty_ok and DisplayServer.get_name() == "headless" else 1)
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
    with tempfile.TemporaryDirectory(prefix="godot-vcs-long-utf8-") as scratch:
        root = Path(scratch).resolve()
        project = root / "project"
        (root / "home").mkdir()
        prepare(project, ROOT / "test-project/addons/godot-kotlin", False)
        git(project, "init", "-qb", "main")
        for state, text in (("before", "雪 before 🙂"), ("after", "橋 after 🙂")):
            (project / "long.txt").write_text("a" * 65532 + text + "\n")
            (project / "unrelated.txt").write_text("Intact control " + state + "\n")
            git(project, "add", "--", "long.txt", "unrelated.txt")
            git(project, "commit", "-qm", "Base" if state == "before" else "Change wide UTF-8 source line")
        oid = git(project, "rev-parse", "HEAD").strip()
        fixtures = {"invalid.txt": b"invalid\xff UTF-8\n", "nul.txt": b"binary\x00 payload\n", "empty.txt": b""}
        for name, data in fixtures.items():
            (project / name).write_bytes(data)
        git(project, "add", "--", *fixtures)
        original = git(project, "show", "--format=", oid, "--", "long.txt")
        deleted = next(line for line in original.split("\n") if line.startswith("-aa"))
        inserted = next(line for line in original.split("\n") if line.startswith("+aa"))
        assert deleted.encode()[65533:65536] == "雪".encode()
        assert inserted.encode()[65533:65536] == "橋".encode()
        (project / "addons/probe/probe.gd").write_text(PROBE)
        (project / "expected-commit.txt").write_text(oid)
        paths = [project / ".git", project / "long.txt", project / "unrelated.txt", *(project / name for name in fixtures)]
        before = fingerprint(paths)
        try:
            result = run(args.engine, project, "--editor", "--disable-crash-handler", "--dap-port", "0", "--lsp-port", "0",
                         expected_version=args.expected_version)
        finally:
            assert fingerprint(paths) == before
            print("VCS_LONG_UTF8_PRESERVATION untouched=true")
        output = result["output"]
        assert "VCS_LONG_UTF8 history=true raw_exact=true headless=true" in output
        assert "VCS_INDEX_UTF8 exact=true binary_refused=true empty=true" in output
        assert "KotlinGitStatus factory: allocated=2 freed=2 live=0" in output
        assert "ERROR:" not in output


if __name__ == "__main__":
    main()
