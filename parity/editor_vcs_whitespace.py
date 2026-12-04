#!/usr/bin/env python3
"""Check lossless line-ending and trailing whitespace display in the native Git panel."""

import argparse
from pathlib import Path
import tempfile

from editor_vcs import ROOT, git, prepare, run

PROBE = r'''@tool
extends EditorPlugin

func _enter_tree() -> void:
	_run.call_deferred()

func _diff(label: String, tree: Tree, item: TreeItem, view: OptionButton) -> bool:
	if tree == null or item == null or view == null:
		return false
	item.select(0)
	tree.item_selected.emit()
	var ok := true
	for mode in [0, 1]:
		view.select(mode)
		view.item_selected.emit(mode)
		var parsed := ""
		for child in EditorInterface.get_base_control().find_children("*", "RichTextLabel", true, false):
			var text: String = child.get_parsed_text()
			if text.begins_with("File: whitespace.txt") or (text.begins_with("Commit:") and "File: whitespace.txt" in text):
				parsed = text
				break
		var slash := String.chr(92)
		var literal := "literal " + slash + slash + "r"
		var matched := (parsed.count("CR-only") == 2 and parsed.count("CR-only" + slash + "r") == 1
			and parsed.count("Spaces" + slash + "x20" + slash + "t") == 1
			and parsed.count(literal) == 2 and parsed.count(literal + slash + "r") == 1)
		print("VCS_NATIVE_WHITESPACE_VIEW area=", label, " mode=", mode, " rendered=", matched)
		if not matched:
			print("VCS_NATIVE_WHITESPACE_RENDERED ", parsed.c_escape())
		ok = ok and matched
	return ok

func _run() -> void:
	for frame in 12:
		await get_tree().process_frame
	var trees: Array[Tree] = [null, null, null]
	var items: Array[TreeItem] = [null, null, null]
	var view: OptionButton
	for candidate in EditorInterface.get_base_control().find_children("*", "Tree", true, false):
		if candidate.get_root() == null:
			continue
		for item in candidate.get_root().get_children():
			var data = item.get_metadata(0)
			var index := -1
			if data is Dictionary and data.get(&"commit_title") == "Remove trailing whitespace":
				index = 0
			elif item.has_meta(&"file_path") and item.get_meta(&"file_path") == "whitespace.txt":
				index = 2 if item.get_button_count(0) == 2 else 1
			if index >= 0:
				trees[index] = candidate
				items[index] = item
	for candidate in EditorInterface.get_base_control().find_children("*", "OptionButton", true, false):
		if candidate.accessibility_name == "View:":
			view = candidate
	var staged := _diff("staged", trees[1], items[1], view)
	var unstaged := _diff("unstaged", trees[2], items[2], view)
	var history := _diff("history", trees[0], items[0], view)
	var adapter := ClassDB.instantiate(&"KotlinGitStatus") as KotlinGitStatus
	var indexed = adapter.indexed_buffer_diff("whitespace.txt", "CR-only\nSpaces\nliteral \\r\n")
	var committed = adapter.commit_history_diff(FileAccess.get_file_as_string("res://expected-commit"))
	adapter.free()
	var raw: bool = indexed.ok and committed.ok and _has_raw_whitespace(indexed.hunks)
	raw = raw and committed.files.size() == 1 and _has_raw_whitespace(committed.files[0].diff_hunks)
	var ok := staged and unstaged and history and raw and DisplayServer.get_name() == "headless"
	print("VCS_NATIVE_WHITESPACE staged=", staged, " unstaged=", unstaged, " history=", history, " raw=", raw, " ok=", ok)
	get_tree().quit(int(not ok))

func _has_raw_whitespace(hunks: Array) -> bool:
	if hunks.size() != 1:
		return false
	var content: Array[String] = []
	for line in hunks[0].diff_lines:
		content.append(line.content)
	return "CR-only\r" in content and "Spaces \t" in content and "literal \\r\r" in content
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, default=ROOT / "tools/Godot.app/Contents/MacOS/Godot")
    parser.add_argument("--extension-dir", type=Path, default=ROOT / "test-project/addons/godot-kotlin")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="godot-native-vcs-whitespace-") as scratch:
        root = Path(scratch).resolve()
        (root / "home").mkdir()
        project = root / "project"
        prepare(project, args.extension_dir, False)
        (project / "addons/probe/probe.gd").write_text(PROBE)
        git(project, "init", "-qb", "main")
        git(project, "config", "core.autocrlf", "false")
        identity = ("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid")
        file = project / "whitespace.txt"
        original = b"CR-only\r\nSpaces \t\nliteral \\r\r\n"
        normalized = b"CR-only\nSpaces\nliteral \\r\n"
        file.write_bytes(original)
        git(project, "add", "--", file.name)
        git(project, *identity, "commit", "-qm", "Initial whitespace")
        file.write_bytes(normalized)
        git(project, *identity, "commit", "-qam", "Remove trailing whitespace")
        (project / "expected-commit").write_text(git(project, "rev-parse", "HEAD").strip())
        file.write_bytes(original)
        git(project, "add", "--", file.name)
        file.write_bytes(normalized)
        git_dir = project / ".git"
        paths = (file, git_dir / "index", git_dir / "refs/heads/main", git_dir / "HEAD")
        snapshot = {path: path.read_bytes() for path in paths}
        try:
            result = run(args.engine, project, "--editor", "--disable-crash-handler", "--dap-port", "0", "--lsp-port", "0")
        finally:
            assert all(path.read_bytes() == data for path, data in snapshot.items())
            assert not list(git_dir.rglob("*.lock"))
        assert "VCS_NATIVE_WHITESPACE staged=true unstaged=true history=true raw=true ok=true" in result["output"]
        assert "ERROR:" not in result["output"]
        assert "KotlinGitStatus factory: allocated=2 freed=2 live=0" in result["output"]


if __name__ == "__main__":
    raise SystemExit(main())
