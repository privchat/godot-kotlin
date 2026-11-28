#!/usr/bin/env python3
"""Confirm a previewed same-tree Git update through the Godot editor menu."""

import argparse
import json
from pathlib import Path
import tempfile

from editor_vcs import ROOT, git, run
from editor_vcs_linked_preview import fixture

PROBE = r'''@tool
extends EditorPlugin

const PREVIEW := "Preview Linked Git Pull"
const APPLY := "Apply Previewed Same-Tree Git Pull"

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

func _run() -> void:
	for frame in 15:
		await get_tree().process_frame
	EditorInterface.set_plugin_enabled("kotlin-buffer-diff", true)
	var facts: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://commits.json"))
	var base := EditorInterface.get_base_control()
	var action := _action(PREVIEW, true)
	var preview := base.find_child("KotlinGitPullPreview", true, false) as ConfirmationDialog
	if not action or preview == null:
		get_tree().quit(1)
		return
	var input := preview.find_child("KotlinGitTrackerInput", true, false) as LineEdit
	input.text = facts.tracker
	preview.get_ok_button().pressed.emit()
	var panel := base.find_child("KotlinGitBufferDiff", true, false) as TextEdit
	var found := panel != null and str(facts.ref_target) in panel.text and str(facts.relation) in panel.text
	var invoked := _action(APPLY, true)
	var dialog := base.find_child("KotlinGitApplySameTree", true, false) as ConfirmationDialog
	var expected := str(facts.expected)
	var mutated := true
	if facts.case == "stale":
		mutated = OS.execute("/usr/bin/git", ["-C", facts.checkout, "update-ref", facts.tracker, facts.replacement]) == 0
	elif facts.case == "symbolic":
		mutated = OS.execute("/usr/bin/git", ["-C", facts.checkout, "symbolic-ref", facts.tracker, facts.alias]) == 0
	var outcome := false
	if facts.case == "different":
		outcome = dialog == null and "Preview a tracker that advances" in panel.text
	elif dialog != null and dialog.visible and facts.ref_target in dialog.dialog_text:
		if facts.case == "cancel":
			dialog.get_cancel_button().pressed.emit()
			await get_tree().process_frame
			outcome = not dialog.visible and facts.ref_target in panel.text
		else:
			dialog.get_ok_button().pressed.emit()
			outcome = expected in panel.text
	EditorInterface.set_plugin_enabled("kotlin-buffer-diff", false)
	await get_tree().process_frame
	var cleanup := not is_instance_valid(panel) and not is_instance_valid(preview) and not is_instance_valid(dialog)
	cleanup = cleanup and not _action(APPLY) and not _action(PREVIEW)
	var passed := found and invoked and outcome and cleanup and mutated
	print("VCS_LINKED_APPLY case=", facts.case, " passed=", passed)
	get_tree().quit(int(not passed))
'''

CASES = ("apply", "cancel", "different", "stale", "symbolic", "no-grant", "index-lock", "pending")
TRACKER = "refs/remotes/origin/empty"
SUCCESS = "Advanced the linked branch to the previewed commit."
REFUSAL = "Git could not apply the previewed Pull."


def check(case, engine, extension_dir):
    with tempfile.TemporaryDirectory(prefix="godot-linked-apply-editor-") as work:
        root = Path(work).resolve()
        (root / "home").mkdir()
        primary, linked, live, facts = fixture(root, extension_dir)
        admin = Path(git(linked, "rev-parse", "--absolute-git-dir").strip())
        branch = git(linked, "symbolic-ref", "HEAD").strip()
        tracker = "refs/remotes/origin/work" if case == "different" else TRACKER
        target = git(linked, "rev-parse", tracker).strip()
        expected = SUCCESS if case == "apply" else REFUSAL
        relation = "changes the committed tree" if case == "different" else "the committed trees match"
        extras = {}
        if case == "index-lock":
            lock = admin / "index.lock"
            lock.write_bytes(b"foreign lock")
            extras[lock] = lock.read_bytes()
        if case == "pending":
            pending = admin / "kotlin-pull-pending"
            pending.mkdir()
            marker = pending / "keep"
            marker.write_bytes(b"transaction")
            extras[marker] = marker.read_bytes()
        before = {path: path.read_bytes() for path in (live, admin / "index", admin / "HEAD", primary / ".git/index")}
        before.update(extras)
        alias = "refs/remotes/origin/alias"
        if case == "symbolic":
            git(primary, "update-ref", alias, target)
        refs = git(primary, "show-ref")
        (linked / "commits.json").write_text(json.dumps({
            "case": case, "tracker": tracker, "ref_target": target, "checkout": str(linked),
            "replacement": facts["target"], "relation": relation, "expected": expected, "alias": alias,
        }))
        (linked / "addons/probe/probe.gd").write_text(PROBE)
        grant = {} if case == "no-grant" else {"GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT": str(linked)}
        result = run(engine, linked, "--editor", write=True, launch_options=grant)["output"]
        assert f"VCS_LINKED_APPLY case={case} passed=true" in result
        assert "ERROR:" not in result and " live=0" in result
        assert before == {path: path.read_bytes() for path in before}
        if case == "apply":
            refs = refs.replace(f"{facts['current']} {branch}\n", f"{target} {branch}\n")
        if case == "stale":
            refs = refs.replace(f"{target} {tracker}\n", f"{facts['target']} {tracker}\n")
        assert git(primary, "show-ref") == refs
        if case == "symbolic":
            assert git(primary, "symbolic-ref", tracker).strip() == alias
        expected_locks = [admin / "index.lock"] if case == "index-lock" else []
        assert list((primary / ".git").rglob("*.lock")) == expected_locks
        assert not list(admin.glob("kotlin-transport-*"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, default=ROOT / "tools/Godot.app/Contents/MacOS/Godot")
    parser.add_argument("--extension-dir", type=Path, default=ROOT / "test-project/addons/godot-kotlin")
    parser.add_argument("--case", choices=CASES, action="append")
    args = parser.parse_args()
    cases = args.case or CASES
    for case in cases:
        check(case, args.engine, args.extension_dir)
    print(f"VCS_LINKED_APPLY_RESULT cases={len(cases)} failures=0")


if __name__ == "__main__":
    main()
