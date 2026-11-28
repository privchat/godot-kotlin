#!/usr/bin/env python3
"""Exercise read-only linked Git recovery through the Godot Tools menu."""

import argparse
from contextlib import ExitStack
import fcntl
import json
from pathlib import Path
import shutil
import sys
import tempfile

from editor_vcs import ROOT, prepare, run
from editor_vcs_buffer_panel import ADDON, PROJECT
sys.path.insert(0, str(ROOT))
from parity.linked_pull_retire import apply_crash, retirement
from parity.linked_pull_rollback import run_rollback
from parity.linked_pull_recovery import EDIT, LEAF, fixture, run_git, snapshot

PROBE = r'''@tool
extends EditorPlugin

const LABEL := "Inspect Linked Git Pull Recovery"

func _enter_tree() -> void:
	_run.call_deferred()

func _action(invoke := false) -> bool:
	for child in EditorInterface.get_base_control().find_children("*", "PopupMenu", true, false):
		var menu := child as PopupMenu
		for index in menu.item_count:
			if menu.get_item_text(index) == LABEL:
				if invoke:
					menu.index_pressed.emit(index)
				return true
	return false

func _run() -> void:
	for frame in 15:
		await get_tree().process_frame
	EditorInterface.set_plugin_enabled("kotlin-buffer-diff", true)
	var facts: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://cases.json"))
	var base := EditorInterface.get_base_control()
	if not _action(true):
		get_tree().quit(2)
		return
	var dialog := base.find_child("KotlinGitPullRecovery", true, false) as ConfirmationDialog
	var mode := dialog.find_child("KotlinGitPullRecoveryMode", true, false) as OptionButton
	var archive := dialog.find_child("KotlinGitPullRecoveryArchive", true, false) as LineEdit
	var panel: TextEdit
	var ok := true
	for item: Dictionary in facts.checks:
		_action(true)
		var index: int = item.mode
		mode.select(index)
		mode.item_selected.emit(index)
		archive.text = item.get("id", "")
		var input_ok := archive.is_visible_in_tree() == (index == 5)
		dialog.get_ok_button().pressed.emit()
		panel = base.find_child("KotlinGitBufferDiff", true, false) as TextEdit
		var passed := input_ok and panel != null and not panel.editable and panel.text.begins_with("Linked Pull Recovery")
		for word: String in item.want:
			passed = passed and word in panel.text
		if not passed and panel != null:
			print("VCS_RECOVERY_UNEXPECTED ", panel.text)
		print("VCS_RECOVERY_VIEW name=", item.name, " passed=", passed)
		ok = ok and passed
		await get_tree().process_frame
	EditorInterface.set_plugin_enabled("kotlin-buffer-diff", false)
	await get_tree().process_frame
	var cleaned := not _action() and not is_instance_valid(archive) and not is_instance_valid(mode)
	cleaned = cleaned and not is_instance_valid(dialog) and not is_instance_valid(panel)
	print("VCS_RECOVERY_CASE name=", facts.case, " cleaned=", cleaned, " ok=", ok and cleaned)
	get_tree().quit(int(not (ok and cleaned)))
'''

CASES = ("empty", "pending", "busy", "completed", "rolled-back", "history", "no-tool")


def view(name, mode, *want, archive=""):
    return {"name": name, "mode": mode, "want": want, "id": archive}


def check(case, engine, extension_dir):
    with tempfile.TemporaryDirectory(prefix="godot-editor-linked-recovery-") as work, ExitStack() as stack:
        root = Path(work).resolve()
        (root / "home").mkdir()
        primary, linked, admin, old, new = fixture(root)
        if case in ("empty", "no-tool"):
            checks = [view("no-tool", 0, "Configure the trusted linked Pull tool")] if case == "no-tool" else [
                view("empty", 0, '"state": "none"'),
                view("empty-history", 4, '"archives": []', '"state": "history"'),
                view("invalid-id", 5, "Enter the exact completed or rolled-back archive ID.", archive="bad"),
            ]
        elif case in ("pending", "busy"):
            apply_crash(root, admin, "index")
            if case == "busy":
                lock = stack.enter_context((admin / "kotlin-pull-owner").open("rb"))
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                checks = [view("busy", 0, "currently owns the recovery journal")]
            else:
                checks = [
                    view("pending", 0, '"state": "pending"'),
                    view("parked-file", 1, '"state": "pending-preimages"', LEAF, old, new),
                ]
        else:
            if case == "rolled-back":
                apply_crash(root, admin, "index")
                result, verdict = run_rollback(linked, old, new)
                assert result == 0, verdict
                checks = [view("rolled-back", 3, '"state": "sealed"', '"slot": "rolled-back"', LEAF)]
            else:
                original = stack.enter_context((linked / LEAF).open("r+b"))
                apply_crash(root, admin, "completed")
                original.seek(0)
                original.write(EDIT)
                original.flush()
                if case == "completed":
                    checks = [view("completed", 2, '"state": "sealed"', '"slot": "completed"',
                                   '"retained_bytes_changed": true', LEAF)]
                else:
                    result, report = retirement(linked, "completed", old, new)
                    assert result == 0, report
                    archive = report["archive_id"]
                    assert retirement(linked, "completed", old, new, archive)[0] == 0
                    checks = [
                        view("history", 4, '"state": "history"', archive, LEAF),
                        view("exact-history", 5, '"state": "historical"', archive,
                             '"retained_file_bytes_changed": true', archive=archive),
                    ]
        prepare(linked, extension_dir, False)
        shutil.copytree(ROOT / "editor-addons" / ADDON, linked / "addons" / ADDON)
        (linked / "project.godot").write_text(PROJECT)
        (linked / "addons/probe/probe.gd").write_text(PROBE)
        (linked / "cases.json").write_text(json.dumps({"case": case, "checks": checks}))
        tools = root / "trusted $tools"
        tools.mkdir()
        for name in ("linked_pull_apply.py", "linked_pull_recovery.py"):
            shutil.copy2(ROOT / name, tools / name)
        launch = {"GODOT_KOTLIN_LINKED_PULL_PYTHON": str(Path(sys.executable).resolve()),
                  "GODOT_KOTLIN_LINKED_PULL_TOOL": "" if case == "no-tool" else str(tools / "linked_pull_apply.py")}
        before = set(admin.rglob("*"))
        protected = snapshot(before | {linked / LEAF, linked / "protected.txt", primary / ".git/index"})
        refs = run_git(primary, "show-ref")
        result = run(engine, linked, "--editor", launch_options=launch)["output"]
        assert f"VCS_RECOVERY_CASE name={case} cleaned=true ok=true" in result
        assert "ERROR:" not in result
        assert set(admin.rglob("*")) == before and snapshot(protected) == protected
        assert run_git(primary, "show-ref") == refs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, default=ROOT / "tools/Godot.app/Contents/MacOS/Godot")
    parser.add_argument("--extension-dir", type=Path, default=ROOT / "test-project/addons/godot-kotlin")
    parser.add_argument("--case", choices=CASES, action="append")
    args = parser.parse_args()
    cases = args.case or CASES
    for case in cases:
        check(case, args.engine, args.extension_dir)
    print(f"VCS_RECOVERY_RESULT cases={len(cases)} failures=0")


if __name__ == "__main__":
    main()
