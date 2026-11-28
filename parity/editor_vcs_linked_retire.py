#!/usr/bin/env python3
"""Settle the editor's linked Pull workflow by moving a sealed archive to history."""

import argparse
import json
from pathlib import Path
import shutil
import sys
import tempfile

from editor_vcs import ROOT, prepare, run
from editor_vcs_buffer_panel import ADDON, PROJECT

sys.path.insert(0, str(ROOT))
from parity.linked_pull_recovery import BRANCH, LEAF, TRACKER, apply_cli, fixture, run_git, snapshot
from parity.linked_pull_retire import apply_crash, invoke, retirement
from parity.linked_pull_rollback import run_rollback

CASES = ("repeat-pull", "rolled-back", "cancel", "missing-grant", "missing-tool", "historical")
MOVED = {"repeat-pull", "rolled-back"}

PROBE = r'''@tool
extends EditorPlugin

func _enter_tree() -> void:
	_run.call_deferred()

func _invoke(label: String) -> bool:
	for item in EditorInterface.get_base_control().find_children("*", "PopupMenu", true, false):
		var menu := item as PopupMenu
		for index in menu.item_count:
			if menu.get_item_text(index) == label:
				menu.index_pressed.emit(index)
				return true
	return false

func _panel() -> TextEdit:
	return EditorInterface.get_base_control().find_child("KotlinGitBufferDiff", true, false) as TextEdit

func _inspect(view: int, archive_id: String) -> ConfirmationDialog:
	_invoke("Inspect Linked Git Pull Recovery")
	var base := EditorInterface.get_base_control()
	var dialog := base.find_child("KotlinGitPullRecovery", true, false) as ConfirmationDialog
	var mode := dialog.find_child("KotlinGitPullRecoveryMode", true, false) as OptionButton
	mode.select(view)
	mode.item_selected.emit(view)
	var archive := dialog.find_child("KotlinGitPullRecoveryArchive", true, false) as LineEdit
	archive.text = archive_id
	dialog.get_ok_button().pressed.emit()
	return dialog

func _repeat_pull(tracker: String) -> bool:
	var base := EditorInterface.get_base_control()
	if not _invoke("Preview Linked Git Pull"):
		return false
	var preview := base.find_child("KotlinGitPullPreview", true, false) as ConfirmationDialog
	var input := preview.find_child("KotlinGitTrackerInput", true, false) as LineEdit
	input.text = tracker
	preview.get_ok_button().pressed.emit()
	if not _invoke("Verify and Apply Linked Git Files"):
		return false
	var apply := base.find_child("KotlinGitApplyFile", true, false) as ConfirmationDialog
	if apply == null or "protected.txt" not in apply.dialog_text:
		return false
	apply.get_ok_button().pressed.emit()
	return "Applied verified linked Pull" in _panel().text

func _run() -> void:
	for frame in 15:
		await get_tree().process_frame
	EditorInterface.set_plugin_enabled("kotlin-buffer-diff", true)
	var facts: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://cases.json"))
	var archive_id: String = facts.archive
	var inspect := _inspect(int(facts.view), archive_id)
	var sealed := archive_id in _panel().text
	await get_tree().process_frame
	var found := _invoke("Move Settled Linked Pull to History")
	var base := EditorInterface.get_base_control()
	var dialog := base.find_child("KotlinGitPullRetire", true, false) as ConfirmationDialog
	var outcome := false
	if bool(facts.refused):
		outcome = dialog == null and str(facts.want) in _panel().text
	elif dialog != null and archive_id in dialog.dialog_text:
		if facts.case == "cancel":
			dialog.get_cancel_button().pressed.emit()
			await get_tree().process_frame
			outcome = not dialog.visible and archive_id in _panel().text
		else:
			dialog.get_ok_button().pressed.emit()
			outcome = "Moved linked Pull archive to history" in _panel().text
			if outcome:
				await get_tree().process_frame
				_inspect(4, "")
				outcome = archive_id in _panel().text
				if outcome and facts.case == "repeat-pull":
					await get_tree().process_frame
					outcome = _repeat_pull(str(facts.tracker))
			if not outcome:
				print("VCS_LINKED_RETIRE_UNEXPECTED ", _panel().text)
	var panel := _panel()
	EditorInterface.set_plugin_enabled("kotlin-buffer-diff", false)
	await get_tree().process_frame
	var cleanup := not is_instance_valid(dialog) and not is_instance_valid(inspect) and not is_instance_valid(panel)
	cleanup = cleanup and not _invoke("Move Settled Linked Pull to History")
	var passed := sealed and found and outcome and cleanup
	print("VCS_LINKED_RETIRE_CASE name=", facts.case, " cleaned=", cleanup, " ok=", passed)
	get_tree().quit(int(not passed))
'''


def next_tracker(root, linked):
    source = root / "source"
    payload = b"second pull from the editor\n"
    (source / "protected.txt").write_bytes(payload)
    run_git(source, "add", "protected.txt")
    run_git(source, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
            "commit", "-qm", "second")
    incoming = run_git(source, "rev-parse", "HEAD")
    run_git(linked, "fetch", "-q", "--no-tags", "--no-write-fetch-head", "--no-auto-maintenance",
            "--refmap=", str(source), incoming)
    run_git(linked, "update-ref", TRACKER, incoming)
    return incoming, payload


def check(case, engine, extension_dir):
    with tempfile.TemporaryDirectory(prefix="godot-editor-linked-retire-") as work:
        root = Path(work).resolve()
        (root / "home").mkdir()
        primary, linked, admin, old, new = fixture(root)
        rolled_back = case == "rolled-back"
        slot = "rolled-back" if rolled_back else "completed"
        if rolled_back:
            apply_crash(root, admin, "index")
            assert run_rollback(linked, old, new)[0] == 0
        else:
            assert apply_cli(linked, old, new)[0] == 0
        source = admin / ("kotlin-pull-" + slot)
        result, report = invoke("linked_pull_recovery.py", linked, "--sealed-slot", slot)
        assert result == 0, report
        archive = report["archive_id"]
        history = admin / "kotlin-pull-history" / archive
        original_inode = source.stat().st_ino
        original = snapshot(source / name for name in ("manifest.json", "swap-file", "swap-index", "settled.json"))
        tip, payload = next_tracker(root, linked) if case == "repeat-pull" else (None, None)
        if case == "historical":
            assert retirement(linked, slot, old, new, archive)[0] == 0
        prepare(linked, extension_dir, False)
        shutil.copytree(ROOT / "editor-addons" / ADDON, linked / "addons" / ADDON)
        (linked / "project.godot").write_text(PROJECT)
        (linked / "addons/probe/probe.gd").write_text(PROBE)
        refusal = {"missing-grant": "grants are required", "missing-tool": "Configure the trusted linked Pull tool",
                   "historical": "Inspect the active completed or rolled-back archive first."}
        (linked / "cases.json").write_text(json.dumps({
            "case": case, "archive": archive, "view": 5 if case == "historical" else 3 if rolled_back else 2,
            "tracker": TRACKER, "refused": case in refusal, "want": refusal.get(case, ""),
        }))
        tools = root / "trusted $tools"
        tools.mkdir()
        entries = ["linked_pull_apply.py", "linked_pull_recovery.py"]
        if case != "missing-tool":
            entries.append("linked_pull_retire.py")
        for name in entries:
            shutil.copy2(ROOT / name, tools / name)
        launch = {"GODOT_KOTLIN_LINKED_PULL_PYTHON": str(Path(sys.executable).resolve()),
                  "GODOT_KOTLIN_LINKED_PULL_TOOL": str(tools / "linked_pull_apply.py")}
        if case != "missing-grant":
            launch["GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT"] = str(linked)
        untouched = snapshot((linked / LEAF, primary / LEAF, primary / ".git/index"))
        linked_index = (admin / "index").read_bytes()
        refs = run_git(primary, "show-ref")
        result = run(engine, linked, "--editor", write=True, launch_options=launch)["output"]
        assert f"VCS_LINKED_RETIRE_CASE name={case} cleaned=true ok=true" in result
        assert "ERROR:" not in result
        assert snapshot(untouched) == untouched
        if case in MOVED or case == "historical":
            assert history.stat().st_ino == original_inode
            retained = snapshot(history / path.name for path in original)
            assert list(retained.values()) == list(original.values())
            if case != "repeat-pull":
                assert not source.exists()
        else:
            assert source.stat().st_ino == original_inode and snapshot(original) == original and not history.exists()
        if case == "repeat-pull":
            assert run_git(linked, "rev-parse", "HEAD") == tip
            assert (linked / "protected.txt").read_bytes() == payload
            assert run_git(linked, "diff", "--name-only") == "" and run_git(linked, "diff", "--cached", "--name-only") == ""
            assert source.stat().st_ino != original_inode
            refs = refs.replace(f"{new} {BRANCH}", f"{tip} {BRANCH}")
        else:
            assert (admin / "index").read_bytes() == linked_index
        assert run_git(primary, "show-ref") == refs
        assert not list((primary / ".git").rglob("*.lock"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, default=ROOT / "tools/Godot.app/Contents/MacOS/Godot")
    parser.add_argument("--extension-dir", type=Path, default=ROOT / "test-project/addons/godot-kotlin")
    parser.add_argument("--case", choices=CASES, action="append")
    args = parser.parse_args()
    cases = args.case or CASES
    for case in cases:
        check(case, args.engine, args.extension_dir)
    print(f"VCS_LINKED_RETIRE_RESULT cases={len(cases)} failures=0")


if __name__ == "__main__":
    main()
