#!/usr/bin/env python3
"""Exercise verified different-tree Pull from Godot's linked worktree menu."""

import argparse
import json
from pathlib import Path
import shutil
import sys
import tempfile

from editor_vcs import ROOT, git, prepare, run
from editor_vcs_buffer_panel import ADDON, PROJECT

PROBE = r'''@tool
extends EditorPlugin

const PREVIEW := "Preview Linked Git Pull"
const APPLY := "Verify and Apply Linked Git File"

func _enter_tree() -> void:
	_run.call_deferred()

func _action(label: String, invoke: bool = false) -> bool:
	for child in EditorInterface.get_base_control().find_children("*", "PopupMenu", true, false):
		var menu := child as PopupMenu
		for index in menu.item_count:
			if menu.get_item_text(index) == label:
				if invoke:
					menu.index_pressed.emit(index)
				return true
	return false

func _open_buffer(path: String) -> CodeEdit:
	var script: Script = load("res://" + path)
	if script == null:
		return null
	EditorInterface.edit_script(script, 0, 0, false)
	var tab := EditorInterface.get_script_editor().get_current_editor()
	return tab.get_base_editor() as CodeEdit if tab != null else null

func _run() -> void:
	for frame in 15:
		await get_tree().process_frame
	EditorInterface.set_plugin_enabled("kotlin-buffer-diff", true)
	var facts: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://commits.json"))
	var mode: String = facts.mode
	var leaf: String = facts.leaf
	var code: CodeEdit
	var original := ""
	var drafted := ""
	if mode == "apply" or mode == "open":
		code = _open_buffer("unrelated.gd" if mode == "apply" else leaf)
		if code == null:
			get_tree().quit(2)
			return
		original = code.text
		code.set_caret_line(0)
		code.set_caret_column(0)
		code.insert_text_at_caret("# unsaved draft\n")
		drafted = code.text
	var base := EditorInterface.get_base_control()
	if not _action(PREVIEW, true):
		get_tree().quit(3)
		return
	var preview := base.find_child("KotlinGitPullPreview", true, false) as ConfirmationDialog
	var input := preview.find_child("KotlinGitTrackerInput", true, false) as LineEdit
	input.text = "refs/remotes/origin/linked"
	preview.get_ok_button().pressed.emit()
	if not _action(APPLY, true):
		get_tree().quit(4)
		return
	var panel := base.find_child("KotlinGitBufferDiff", true, false) as TextEdit
	var dialog := base.find_child("KotlinGitApplyFile", true, false) as ConfirmationDialog
	var outcome := false
	var expected: String = facts.expected
	if mode in ["open", "dirty", "no-tool", "foreign-tool", "aliased-tool", "no-grant"]:
		outcome = dialog == null and expected in panel.text
	elif dialog != null and dialog.visible and leaf in dialog.dialog_text and str(facts.new) in dialog.dialog_text:
		if mode == "cancel":
			dialog.get_cancel_button().pressed.emit()
			await get_tree().process_frame
			outcome = not dialog.visible
		else:
			if mode == "late-open":
				code = _open_buffer(leaf)
				if code == null:
					get_tree().quit(5)
					return
				original = code.text
				code.set_caret_line(0)
				code.set_caret_column(0)
				code.insert_text_at_caret("# unsaved draft\n")
				drafted = code.text
			elif mode == "late-disk":
				var file := FileAccess.open("res://" + leaf, FileAccess.WRITE)
				file.store_string("outside editor\n")
				file.close()
			dialog.get_ok_button().pressed.emit()
			outcome = expected in panel.text
			if not outcome:
				print("VCS_LINKED_FILE_OUTPUT ", panel.text)
	var undo := true
	if code != null:
		undo = drafted != original and code.text == drafted and code.has_undo()
		code.undo()
		undo = undo and code.text == original and code.has_redo()
		code.redo()
		undo = undo and code.text == drafted
		code.undo()
	EditorInterface.set_plugin_enabled("kotlin-buffer-diff", false)
	await get_tree().process_frame
	var cleanup := not is_instance_valid(panel) and not is_instance_valid(preview) and not is_instance_valid(dialog)
	cleanup = cleanup and not _action(APPLY) and not _action(PREVIEW)
	var ok := outcome and undo and cleanup
	print("VCS_LINKED_FILE case=", mode, " outcome=", outcome, " undo=", undo, " cleanup=", cleanup, " ok=", ok)
	get_tree().quit(int(not ok))
'''

CASES = ("apply", "cancel", "open", "late-open", "dirty", "late-disk", "no-tool", "foreign-tool", "aliased-tool", "no-grant")
AUTHOR = ("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid")
OLD = "extends Node\n# original\n"
NEW = "extends Node\n# incoming\n"
REF = "refs/remotes/origin/linked"
EXPECTED = {
    "apply": "Applied verified linked Pull",
    "open": "Close the affected file",
    "late-open": "after verification",
    "dirty": "has local contents",
    "late-disk": "has local contents",
    "no-tool": "Configure the trusted linked Pull tool",
    "foreign-tool": "Configure the trusted linked Pull tool",
    "aliased-tool": "Configure the trusted linked Pull tool",
    "no-grant": "grants are required",
}


def check(case, engine, extension_dir):
    with tempfile.TemporaryDirectory(prefix="godot-linked-file-editor-") as work:
        root = Path(work).resolve()
        (root / "home").mkdir()
        primary = root / "primary"
        primary.mkdir()
        git(primary, "init", "-qb", "main")
        leaf = "victim.gd" if case in ("open", "late-open") else "story notes.txt"
        (primary / leaf).write_text(OLD)
        (primary / "unrelated.gd").write_text("extends Node\n# original unrelated\n")
        git(primary, "add", "--", leaf, "unrelated.gd")
        git(primary, *AUTHOR, "commit", "-qm", "base")
        old = git(primary, "rev-parse", "HEAD").strip()
        (primary / leaf).write_text(NEW)
        git(primary, *AUTHOR, "commit", "-qam", "incoming")
        new = git(primary, "rev-parse", "HEAD").strip()
        git(primary, "update-ref", REF, new)
        linked = root / 'linked $literal'
        git(primary, "worktree", "add", "-qb", "checked-out", str(linked), old)
        admin = Path(git(linked, "rev-parse", "--absolute-git-dir").strip())
        prepare(linked, extension_dir, False)
        shutil.copytree(ROOT / "editor-addons" / ADDON, linked / "addons" / ADDON)
        (linked / "project.godot").write_text(PROJECT)
        (linked / "addons/probe/probe.gd").write_text(PROBE)
        (linked / "commits.json").write_text(json.dumps({
            "mode": case, "leaf": leaf, "new": new, "expected": EXPECTED.get(case, ""),
        }))
        tool_home = linked if case in ("foreign-tool", "aliased-tool") else root / 'tools $literal "quoted"'
        tool_home.mkdir(exist_ok=True)
        for source in ("linked_pull_apply.py", "linked_pull_recovery.py"):
            shutil.copy2(ROOT / source, tool_home / source)
        tool = tool_home / "linked_pull_apply.py"
        if case == "aliased-tool":
            alias = root / "aliased"
            alias.symlink_to(tool_home, target_is_directory=True)
            tool = alias / tool.name
        launch = {"GODOT_KOTLIN_LINKED_PULL_PYTHON": str(Path(sys.executable).resolve())}
        if case != "no-tool":
            launch["GODOT_KOTLIN_LINKED_PULL_TOOL"] = str(tool)
        if case != "no-grant":
            launch["GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT"] = str(linked)
        live = linked / leaf
        if case == "dirty":
            live.write_text("outside editor\n")
        refs = git(primary, "show-ref")
        primary_index = (primary / ".git/index").read_bytes()
        linked_index = (admin / "index").read_bytes()
        unrelated = (linked / "unrelated.gd").read_bytes()
        result = run(engine, linked, "--editor", write=True, launch_options=launch)["output"]
        assert f"VCS_LINKED_FILE case={case} outcome=true undo=true cleanup=true ok=true" in result
        assert "ERROR:" not in result and "factory: allocated=1 freed=1 live=0" in result
        assert (primary / ".git/index").read_bytes() == primary_index
        assert (primary / leaf).read_text() == NEW
        assert (linked / "unrelated.gd").read_bytes() == unrelated
        if case == "apply":
            assert live.read_text() == NEW and git(linked, "diff", "--name-only") == ""
            assert git(linked, "diff", "--cached", "--name-only") == ""
            refs = refs.replace(f"{old} refs/heads/checked-out\n", f"{new} refs/heads/checked-out\n")
            archive = admin / "kotlin-pull-completed"
            assert archive.is_dir()
            assert any(path.is_file() and path.read_bytes() == OLD.encode() for path in archive.iterdir())
        else:
            assert live.read_text() == ("outside editor\n" if case in ("dirty", "late-disk") else OLD)
            assert (admin / "index").read_bytes() == linked_index
            assert not list(admin.glob("kotlin-pull-*"))
        assert git(primary, "show-ref") == refs and not list((primary / ".git").rglob("*.lock"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, default=ROOT / "tools/Godot.app/Contents/MacOS/Godot")
    parser.add_argument("--extension-dir", type=Path, default=ROOT / "test-project/addons/godot-kotlin")
    parser.add_argument("--case", choices=CASES, action="append")
    args = parser.parse_args()
    cases = args.case or CASES
    for case in cases:
        check(case, args.engine, args.extension_dir)
    print(f"VCS_LINKED_FILE_RESULT cases={len(cases)} failures=0")


if __name__ == "__main__":
    main()
