#!/usr/bin/env python3
"""Check whitespace and metadata-only diffs in the native Git panel."""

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
		var parsed := _diff_text("whitespace.txt")
		var slash := String.chr(92)
		var literal := "literal " + slash + slash + "r"
		var matched := (parsed.count("CR-only") == 2 and parsed.count("CR-only" + slash + "r") == 1
			and parsed.count("Spaces" + slash + "x20" + slash + "t") == 1
			and parsed.count(literal) == 2 and parsed.count(literal + slash + "r") == 1)
		var eof := parsed.count(slash + " No newline at end of file") == 1
		print("VCS_NATIVE_WHITESPACE_VIEW area=", label, " mode=", mode, " rendered=", matched, " eof=", eof)
		if not matched or not eof:
			print("VCS_NATIVE_WHITESPACE_RENDERED ", parsed.c_escape())
		ok = ok and matched and eof
	return ok

func _diff_text(path: String) -> String:
	var heading := "File: " + path
	for child in EditorInterface.get_base_control().find_children("*", "RichTextLabel", true, false):
		var text: String = child.get_parsed_text()
		if text.begins_with(heading) or (text.begins_with("Commit:") and heading in text):
			return text
	return ""

func _only_eof(label: String, tree: Tree, item: TreeItem, view: OptionButton) -> bool:
	if tree == null or item == null or view == null:
		return false
	item.select(0)
	tree.item_selected.emit()
	var ok := true
	for mode in [0, 1]:
		view.select(mode)
		view.item_selected.emit(mode)
		var text := _diff_text("only eof.txt")
		var marker := String.chr(92) + " No newline at end of file"
		var matched := text.count("Same text") == 2 and text.count("Same text\n" + marker) == 1
		print("VCS_NATIVE_EOF_ONLY area=", label, " mode=", mode, " rendered=", matched)
		if not matched:
			print("VCS_NATIVE_EOF_ONLY_RENDERED ", text.c_escape())
		ok = ok and matched
	return ok

func _untracked(path: String, tree: Tree, item: TreeItem, view: OptionButton, unterminated: bool) -> bool:
	var wanted := not OS.get_environment("GODOT_KOTLIN_VCS_SHOW_UNTRACKED_ROOT").is_empty()
	var visible := tree != null and item != null
	var valid := visible == wanted
	var shown := true
	if wanted and visible and view != null:
		item.select(0)
		tree.item_selected.emit()
		for mode in [0, 1]:
			view.select(mode)
			view.item_selected.emit(mode)
			var text := _diff_text(path)
			var slash := String.chr(92)
			var marker := slash + " No newline at end of file"
			var matched := "Terminated line" in text and marker not in text
			if unterminated:
				matched = ("Untracked CR" + slash + "r" in text and "Untracked tail" + slash + "x20" + slash + "t" in text
					and "literal untracked " + slash + slash + "r" + slash + "r" in text
					and text.count(marker) == 1)
			print("VCS_NATIVE_UNTRACKED_WHITESPACE_VIEW path=", path, " mode=", mode, " rendered=", matched)
			if not matched:
				print("VCS_NATIVE_UNTRACKED_WHITESPACE_RENDERED ", text.c_escape())
			shown = shown and matched
	elif wanted:
		shown = false
	var ok := shown and valid
	print("VCS_NATIVE_UNTRACKED_WHITESPACE grant=", wanted, " visible=", visible, " ok=", ok, " path=", path)
	return ok

func _metadata_views(rows: Dictionary, view: OptionButton) -> bool:
	if view == null:
		return false
	var passed := true
	for key in [
		["staged", "mode only 雪.txt", false], ["unstaged", "mode only 雪.txt", false],
		["staged", "binary data.dat", false], ["unstaged", "binary data.dat", false],
		["staged", "empty addition.txt", false], ["unstaged", "empty deletion.txt", false],
		["staged", "text deletion.txt", true]
	]:
		var path: String = key[1]
		var row: Array = rows.get([key[0], path], [])
		if row.is_empty():
			print("VCS_NATIVE_METADATA_MISSING area=", key[0], " path=", path)
			passed = false
			continue
		var tree: Tree = row[0]
		var item: TreeItem = row[1]
		item.select(0)
		tree.item_selected.emit()
		for mode in [0, 1]:
			view.select(mode)
			view.item_selected.emit(mode)
			var text := _diff_text(path)
			var correct := text.begins_with("File: " + path) and "File: /dev/null" not in text
			if key[2]:
				correct = correct and "Removed text" in text
			else:
				correct = correct and "@@" not in text
			print("VCS_NATIVE_METADATA_VIEW area=", key[0], " mode=", mode, " path=", path, " rendered=", correct)
			passed = passed and correct
	return passed

func _run() -> void:
	for frame in 12:
		await get_tree().process_frame
	var trees: Array[Tree] = [null, null, null, null, null, null, null]
	var items: Array[TreeItem] = [null, null, null, null, null, null, null]
	var view: OptionButton
	var metadata := {}
	for candidate in EditorInterface.get_base_control().find_children("*", "Tree", true, false):
		if candidate.get_root() == null:
			continue
		for item in candidate.get_root().get_children():
			var data = item.get_metadata(0)
			var index := -1
			if data is Dictionary and data.get(&"commit_title") == "Remove trailing whitespace":
				index = 0
			elif item.has_meta(&"file_path"):
				var path: String = item.get_meta(&"file_path")
				var area := "unstaged" if item.get_button_count(0) == 2 else "staged"
				metadata[[area, path]] = [candidate, item]
				match path:
					"whitespace.txt":
						index = 2 if item.get_button_count(0) == 2 else 1
					"untracked whitespace.txt":
						index = 3
					"untracked terminated.txt":
						index = 4
					"only eof.txt":
						index = 6 if item.get_button_count(0) == 2 else 5
			if index >= 0:
				trees[index] = candidate
				items[index] = item
	for candidate in EditorInterface.get_base_control().find_children("*", "OptionButton", true, false):
		if candidate.accessibility_name == "View:":
			view = candidate
	var staged := _diff("staged", trees[1], items[1], view)
	var unstaged := _diff("unstaged", trees[2], items[2], view)
	var history := _diff("history", trees[0], items[0], view)
	var staged_eof := _only_eof("staged", trees[5], items[5], view)
	var unstaged_eof := _only_eof("unstaged", trees[6], items[6], view)
	var adapter := ClassDB.instantiate(&"KotlinGitStatus") as KotlinGitStatus
	var indexed = adapter.indexed_buffer_diff("whitespace.txt", "CR-only\nSpaces\nliteral \\r\n")
	var committed = adapter.commit_history_diff(FileAccess.get_file_as_string("res://expected-commit"))
	adapter.free()
	var raw: bool = indexed.ok and committed.ok and _has_raw_whitespace(indexed.hunks)
	raw = raw and committed.files.size() == 1 and _has_raw_whitespace(committed.files[0].diff_hunks)
	var untracked_ok := _untracked("untracked whitespace.txt", trees[3], items[3], view, true)
	var terminated_ok := _untracked("untracked terminated.txt", trees[4], items[4], view, false)
	var ok := (staged and unstaged and history and raw and untracked_ok and terminated_ok
		and staged_eof and unstaged_eof and _metadata_views(metadata, view)
		and DisplayServer.get_name() == "headless")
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
        normalized = b"CR-only\nSpaces\nliteral \\r"
        only_eof = project / "only eof.txt"
        only_eof.write_bytes(b"Same text\n")
        file.write_bytes(original)
        mode_only = project / "mode only 雪.txt"
        mode_only.write_text("no changes to executable content\n")
        binary = project / "binary data.dat"
        binary.write_bytes(b"\x00base")
        empty_delete = project / "empty deletion.txt"
        empty_delete.touch()
        text_delete = project / "text deletion.txt"
        text_delete.write_text("Removed text\n")
        git(project, "config", "core.filemode", "true")
        git(project, "add", "--", file.name, only_eof.name, mode_only.name, binary.name,
            empty_delete.name, text_delete.name)
        git(project, *identity, "commit", "-qm", "Initial whitespace")
        file.write_bytes(normalized)
        git(project, *identity, "commit", "-qam", "Remove trailing whitespace")
        (project / "expected-commit").write_text(git(project, "rev-parse", "HEAD").strip())
        file.write_bytes(original)
        only_eof.write_bytes(b"Same text")
        git(project, "add", "--", file.name, only_eof.name)
        file.write_bytes(normalized)
        only_eof.write_bytes(b"Same text\n")
        git(project, "update-index", "--chmod=+x", "--", mode_only.name)
        binary.write_bytes(b"\x00staged")
        empty_add = project / "empty addition.txt"
        empty_add.touch()
        git(project, "add", "--", binary.name, empty_add.name)
        binary.write_bytes(b"\x00disk")
        empty_delete.unlink()
        git(project, "rm", "--", text_delete.name)
        untracked = project / "untracked whitespace.txt"
        untracked.write_bytes(b"Untracked CR\r\nUntracked tail \t\nliteral untracked \\r\r")
        terminated = project / "untracked terminated.txt"
        terminated.write_bytes(b"Terminated line\n")
        git_dir = project / ".git"
        paths = (file, untracked, terminated, only_eof, mode_only, binary, empty_add,
                 git_dir / "index", git_dir / "refs/heads/main", git_dir / "HEAD")
        snapshot = {path: path.read_bytes() for path in paths}
        mode_before = mode_only.stat().st_mode
        for grant in (False, True):
            options = {"GODOT_KOTLIN_VCS_SHOW_UNTRACKED_ROOT": str(project)} if grant else {}
            try:
                result = run(args.engine, project, "--editor", "--disable-crash-handler",
                             "--dap-port", "0", "--lsp-port", "0", launch_options=options)
            finally:
                assert all(path.read_bytes() == data for path, data in snapshot.items())
                assert mode_only.stat().st_mode == mode_before
                assert not empty_delete.exists() and not text_delete.exists()
                assert not list(git_dir.rglob("*.lock"))
            expected = str(grant).lower()
            assert "VCS_NATIVE_WHITESPACE staged=true unstaged=true history=true raw=true ok=true" in result["output"]
            for path in (untracked, terminated):
                assert (f"VCS_NATIVE_UNTRACKED_WHITESPACE grant={expected} visible={expected} ok=true "
                        f"path={path.name}") in result["output"]
            assert "ERROR:" not in result["output"]
            assert "KotlinGitStatus factory: allocated=2 freed=2 live=0" in result["output"]


if __name__ == "__main__":
    raise SystemExit(main())
