#!/usr/bin/env python3
"""Verify literal commit text and selected diffs in the native read-only Git panel."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from editor_vcs import EXPECTED_VERSION, ROOT, git, prepare, run

PROBE = r'''@tool
extends EditorPlugin

func _enter_tree() -> void:
	_verify.call_deferred()

func _verify() -> void:
	for frame in range(12):
		await get_tree().process_frame
	var expected: Array = JSON.parse_string(FileAccess.get_file_as_string("res://history-expected.json"))
	var base := EditorInterface.get_base_control()
	var history: Tree
	var items: Array[TreeItem] = []
	for tree: Tree in base.find_children("*", "Tree", true, false):
		if tree.get_root() == null:
			continue
		for item: TreeItem in tree.get_root().get_children():
			var info: Variant = item.get_metadata(0)
			if info is Dictionary and info.has(&"commit_id"):
				history = tree
				items.append(item)
	var ordered := items.size() == expected.size()
	var exact := ordered
	var timestamps := ordered
	if ordered:
		for index in range(items.size()):
			var row: Dictionary = items[index].get_metadata(0)
			var wanted: Dictionary = expected[index]
			ordered = ordered and row.get(&"commit_id") == wanted["id"]
			exact = exact and row.get(&"commit_title") == wanted["title"] and row.get(&"commit_subtitle") == wanted["body"] \
				and row.get(&"commit_author") == wanted["author"]
			timestamps = timestamps and row.get(&"commit_unix_timestamp") == int(wanted["time"]) \
				and row.get(&"commit_date_string").ends_with(wanted["zone"])
	var selected := false
	if ordered and history != null:
		var control := items[2]
		control.select(0)
		history.item_selected.emit()
		for label: RichTextLabel in base.find_children("*", "RichTextLabel", true, false):
			var diff := label.get_parsed_text()
			selected = selected or ("File: history.txt" in diff and "Root payload" in diff and "Control payload 雪" in diff)
	var passed := ordered and exact and timestamps and selected and DisplayServer.get_name() == "headless"
	print("VCS_HISTORY_FRAMING rows=", items.size(), " ordered=", ordered, " exact=", exact,
		" timestamps=", timestamps, " selected_diff=", selected)
	get_tree().quit(0 if passed else 1)
'''


def history(project, oversized_entry=False):
    cases = [
        ("History root", "", "Fixture", "Root payload"),
        ("Control\x1f title", "Body \x1e middle \x1f 雪", "Literal \x1f 作者", "Control payload 雪"),
        ("One-line record", "", "Fixture", "One-line payload"),
        ("", "", "Fixture", "Empty subject payload"),
    ]
    if oversized_entry:
        cases.insert(2, ("Oversized diagnostic", "build diagnostic row\n" * 60_000, "Fixture", "Large payload"))
    rows = []
    for offset, (title, body, author, contents) in enumerate(cases):
        (project / "history.txt").write_text(contents + "\n")
        git(project, "add", "--", "history.txt")
        stamp = 1_700_000_000 + offset
        env = {
            "PATH": "/usr/bin:/bin", "LC_ALL": "C", "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_AUTHOR_DATE": f"{stamp} +0545",
            "GIT_COMMITTER_DATE": f"{stamp} +0545",
        }
        message = title + ("\n\n" + body if body else "")
        message_file = project.parent / "commit-message.txt"
        message_file.write_text(message)
        subprocess.run(
            ["/usr/bin/git", "-C", str(project), "-c", f"user.name={author}",
             "-c", "user.email=fixture@example.invalid", "commit", "--allow-empty-message", "-qF", str(message_file)],
            env=env, check=True, capture_output=True,
        )
        if title == "Oversized diagnostic":
            continue
        rows.append(dict(id=git(project, "rev-parse", "HEAD").strip(), title=title, body=body,
                         author=author, time=stamp, zone="+05:45"))
    return list(reversed(rows))


def snapshot(paths):
    return {
        str(file): hashlib.sha256(file.read_bytes()).hexdigest()
        for path in paths
        for file in ([path] if path.is_file() else sorted(path.rglob("*")))
        if file.is_file()
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, default=ROOT / "tools/Godot.app/Contents/MacOS/Godot")
    parser.add_argument("--extension-dir", type=Path, default=ROOT / "test-project/addons/godot-kotlin")
    parser.add_argument("--expected-version", default=EXPECTED_VERSION)
    parser.add_argument("--oversized-entry", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="godot-vcs-history-framing-") as scratch:
        root = Path(scratch).resolve()
        project = root / "project"
        (root / "home").mkdir()
        capture = root / "capture"
        capture.mkdir()
        prepare(project, args.extension_dir, False)
        git(project, "init", "-qb", "main")
        (project / "history-expected.json").write_text(json.dumps(history(project, args.oversized_entry)) + "\n")
        (project / "addons/probe/probe.gd").write_text(PROBE)
        paths = [project / ".git", project / "history.txt"]
        before = snapshot(paths)
        try:
            result = run(args.engine, project, "--editor", "--disable-crash-handler", "--dap-port", "0", "--lsp-port", "0",
                         expected_version=args.expected_version, launch_options={"TMPDIR": str(capture)})
        finally:
            assert snapshot(paths) == before
            assert not list(capture.glob("kotlin-git-history-*"))
            print("VCS_HISTORY_FRAMING_PRESERVATION index=true refs=true worktree=true temporary_clean=true")
        assert "VCS_HISTORY_FRAMING rows=4 ordered=true exact=true timestamps=true selected_diff=true" in result["output"]
        assert "KotlinGitStatus factory: allocated=1 freed=1 live=0" in result["output"]
        budget = "KotlinGitStatus omitted 1 Git history entries beyond the byte budget"
        assert (budget in result["output"]) == args.oversized_entry
        if args.oversized_entry:
            print("VCS_HISTORY_BUDGET oversized_omitted=true neighbors_exact=true")
        assert "ERROR:" not in result["output"]


if __name__ == "__main__":
    main()
