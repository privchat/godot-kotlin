#!/usr/bin/env python3
"""Resume or roll back real interrupted linked Pulls from Godot's Tools menu."""

import argparse
import json
from pathlib import Path
import shutil
import sys
import tempfile

from editor_vcs import ROOT, prepare, run
from editor_vcs_buffer_panel import ADDON, PROJECT

sys.path.insert(0, str(ROOT))
from parity.linked_pull_advanced_tracker import diverge
from parity.linked_pull_created_directory import kill
from parity.linked_pull_modes import AUTHOR
from parity.linked_pull_recovery import BRANCH, LEAF, TRACKER, fixture, run_git, snapshot
from parity.linked_pull_retire import advance, apply_crash, invoke

CASES = ("resume", "rollback", "rollback-new-directory", "rollback-multi-directory", "rollback-partial-directories", "rollback-nested-directory", "cancel", "missing-grant", "no-inspection", "late-disk", "late-open",
         "finalize", "finalize-open", "finalize-late-disk", "finalize-missing-grant",
         "archive-drift", "archive-settled", "archive-no-receipt", "archive-foreign-lock", "archive-reflogs",
         "tracker-advanced", "tracker-stale", "tracker-diverged", "tracker-unpublished")
DIRECTORY_ROLLBACKS = {"rollback-new-directory", "rollback-multi-directory", "rollback-partial-directories", "rollback-nested-directory"}
MUTATING = DIRECTORY_ROLLBACKS | {"resume", "rollback", "finalize", "finalize-open", "archive-drift", "archive-settled", "tracker-advanced", "archive-reflogs"}
INSPECTION_REFUSALS = {
    "archive-no-receipt": "no durable publication receipt",
    "archive-foreign-lock": "index lock does not belong",
    "tracker-diverged": "Git did not confirm the recovery layout or ref",
    "tracker-unpublished": "the linked Pull has not published at the recorded branch tip",
}

PROBE = r'''@tool
extends EditorPlugin

func _enter_tree() -> void:
	_run.call_deferred()

func _action(label: String, invoke := false) -> bool:
	for item in EditorInterface.get_base_control().find_children("*", "PopupMenu", true, false):
		var menu := item as PopupMenu
		for index in menu.item_count:
			if menu.get_item_text(index) == label:
				if invoke:
					menu.index_pressed.emit(index)
				return true
	return false

func _panel() -> TextEdit:
	return EditorInterface.get_base_control().find_child("KotlinGitBufferDiff", true, false) as TextEdit

func _run() -> void:
	for frame in 15:
		await get_tree().process_frame
	EditorInterface.set_plugin_enabled("kotlin-buffer-diff", true)
	var facts: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://cases.json"))
	var base := EditorInterface.get_base_control()
	var inspect: ConfirmationDialog
	var prepared := true
	if facts.case != "no-inspection":
		_action("Inspect Linked Git Pull Recovery", true)
		inspect = base.find_child("KotlinGitPullRecovery", true, false) as ConfirmationDialog
		if facts.archive_only:
			var mode := inspect.find_child("KotlinGitPullRecoveryMode", true, false) as OptionButton
			mode.select(6)
		inspect.get_ok_button().pressed.emit()
		if str(facts.inspect_refusal).is_empty():
			prepared = str(facts.operation) in _panel().text and str(facts.leaf) in _panel().text
		else:
			prepared = str(facts.inspect_refusal) in _panel().text
		await get_tree().process_frame
	var found := _action("Recover Inspected Pending Pull", true)
	var dialog := base.find_child("KotlinGitPullPendingAction", true, false) as ConfirmationDialog
	var result := false
	var undo := true
	if facts.case == "no-inspection" or not str(facts.inspect_refusal).is_empty():
		result = dialog == null and "Inspect the recoverable pending transaction" in _panel().text
	elif dialog != null and str(facts.old) in dialog.dialog_text and str(facts.new) in dialog.dialog_text:
		var choice := dialog.find_child("KotlinGitPullPendingActionMode", true, false) as OptionButton
		if facts.archive_only:
			var offers_release := "Release this journal's verified index lock." in dialog.dialog_text
			var caption := "Archive the publication verified by Git reflogs" if facts.case == "archive-reflogs" \
				else "Archive the verified publication receipt"
			if choice.item_count != 1 or choice.get_item_text(0) != caption \
				or offers_release != (facts.case in ["archive-drift", "archive-reflogs"]):
				get_tree().quit(3)
				return
		elif str(facts.case).begins_with("finalize") or not str(facts.expected_tracker).is_empty():
			if choice.item_count != 1 or choice.get_item_text(0) != "Finalize the published fast-forward" \
				or (not str(facts.expected_tracker).is_empty() and not str(facts.expected_tracker) in dialog.dialog_text):
				get_tree().quit(2)
				return
		if facts.case == "cancel":
			dialog.get_cancel_button().pressed.emit()
			await get_tree().process_frame
			result = not dialog.visible and str(facts.operation) in _panel().text
		else:
			choice.select(int(facts.case == "resume" or facts.case == "late-disk"))
			if facts.case == "tracker-stale":
				var project := ProjectSettings.globalize_path("res://")
				var git_exit := OS.execute("/usr/bin/git", ["-C", project, "update-ref",
					str(facts.tracker_ref), str(facts.new), str(facts.expected_tracker)])
				if git_exit != 0:
					get_tree().quit(4)
					return
			if facts.case in ["late-disk", "finalize-late-disk"]:
				var file := FileAccess.open("res://" + str(facts.leaf), FileAccess.WRITE)
				file.store_string("late disk edit\n")
				file.close()
			var code: CodeEdit
			var original := ""
			var draft := ""
			if facts.case in ["late-open", "finalize-open"]:
				var script: Script = load("res://" + str(facts.leaf))
				EditorInterface.edit_script(script, 0, 0, false)
				code = EditorInterface.get_script_editor().get_current_editor().get_base_editor() as CodeEdit
				original = code.text
				code.set_caret_line(0)
				code.set_caret_column(0)
				code.insert_text_at_caret("# an unsaved edit\n")
				draft = code.text
			dialog.get_ok_button().pressed.emit()
			result = str(facts.want) in _panel().text
			if code != null:
				undo = original != draft and code.text == draft and code.has_undo()
				code.undo()
				undo = undo and code.text == original and code.has_redo()
			if not result:
				print("VCS_PENDING_ACTION_UNEXPECTED ", _panel().text)
	var panel := _panel()
	EditorInterface.set_plugin_enabled("kotlin-buffer-diff", false)
	await get_tree().process_frame
	var clean := not _action("Recover Inspected Pending Pull") and not is_instance_valid(dialog)
	clean = clean and not is_instance_valid(inspect) and not is_instance_valid(panel)
	var ok := prepared and found and result and clean and undo
	print("VCS_PENDING_ACTION_CASE name=", facts.case, " undo=", undo, " cleaned=", clean, " ok=", ok)
	get_tree().quit(int(not ok))
'''


def fixture_material(root, special):
    if not special:
        return (*fixture(root), LEAF)
    leaf = "victim.gd"
    primary, linked, source = (root / name for name in ("primary", "linked", "source"))
    user = ("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid")
    run_git(root, "init", "-qb", "main", str(primary))
    (primary / leaf).write_text("extends Node\n# original\n")
    run_git(primary, "add", leaf)
    run_git(primary, *user, "commit", "-qm", "base")
    old = run_git(primary, "rev-parse", "HEAD")
    run_git(primary, "worktree", "add", "-qb", BRANCH.removeprefix("refs/heads/"), str(linked), old)
    run_git(root, "clone", "--no-hardlinks", "-q", str(primary), str(source))
    (source / leaf).write_text("extends Node\n# incoming\n")
    run_git(source, *user, "commit", "-qam", "incoming")
    new = run_git(source, "rev-parse", "HEAD")
    run_git(linked, "fetch", "-q", "--no-tags", "--no-write-fetch-head", "--no-auto-maintenance",
            "--refmap=", str(source), new)
    run_git(linked, "update-ref", TRACKER, new)
    admin = Path(run_git(linked, "rev-parse", "--absolute-git-dir"))
    return primary, linked, admin, old, new, leaf


def check(case, engine, extension_dir):
    with tempfile.TemporaryDirectory(prefix="godot-editor-linked-pending-") as work:
        root = Path(work).resolve()
        (root / "home").mkdir()
        archive_only = case.startswith("archive-")
        advanced_tracker = case.startswith("tracker-")
        published = archive_only or case.startswith("finalize") or (advanced_tracker and case != "tracker-unpublished")
        primary, linked, admin, old, new, leaf = fixture_material(root, case in ("late-open", "finalize-open"))
        live_path, index_path = linked / leaf, admin / "index"
        original = live_path.read_bytes()
        phase = {"archive-settled": "unlocked", "archive-no-receipt": "before-publication-record",
                 "archive-reflogs": "before-publication-record",
                 "resume": "worktree"}.get(case, "ref" if published else "index")
        if advanced_tracker and published:
            phase = "before-publication-record"
        added = []
        if case in DIRECTORY_ROLLBACKS:
            nested = case == "rollback-nested-directory"
            levels = "levels/inner" if nested else "levels"
            added = [f"{levels}/first.txt", f"{levels}/second.txt"]
            paths = ["levels"]
            if case != "rollback-new-directory":
                quests = "quests/floor" if nested else "quests"
                added.append(f"{quests}/third.txt")
                paths.append("quests")
            for relative in added:
                file = primary / relative
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text(file.name)
            run_git(primary, "add", *paths)
            run_git(primary, *AUTHOR, "commit", "-qm", "Add project directory")
            new = run_git(primary, "rev-parse", "HEAD")
            run_git(primary, "update-ref", TRACKER, new)
            kill("created-directory-1" if case in ("rollback-partial-directories", "rollback-nested-directory") else "file-1",
                 linked, primary, admin, old, new)
        else:
            apply_crash(root, admin, phase)
        inspect_refusal = INSPECTION_REFUSALS.get(case, "")
        tracker = ""
        if advanced_tracker:
            tracker = diverge(root, linked, old) if case == "tracker-diverged" else advance(root, linked)
            assert not (admin / "kotlin-pull-pending" / "published.json").exists()
        if archive_only:
            later = advance(root, linked)
            run_git(linked, "update-ref", BRANCH, later)
            if case == "archive-no-receipt":
                run_git(linked, "reflog", "expire", "--expire=all", "HEAD")
            if case == "archive-reflogs":
                assert not (admin / "kotlin-pull-pending" / "published.json").exists()
                live_path.write_bytes(b"keep the checkout edit after reflog publication")
            if case == "archive-foreign-lock":
                lock = admin / "index.lock"
                lock.unlink()
                lock.write_bytes(b"foreign index lock")
            if case == "archive-settled":
                live_path.write_bytes(b"keep the disk edit after publication")
            code, report = invoke("linked_pull_recovery.py", linked, "--pending-publication")
            if inspect_refusal:
                assert code == 1 and inspect_refusal in report["reason"], report
            else:
                assert code == 0 and report["state"] == "archive-published", report
                assert report["operation"]["owned_index_lock"] == (case in ("archive-drift", "archive-reflogs")), report
                if case == "archive-reflogs":
                    assert report["operation"]["publication_evidence"] == "reflogs", report
        else:
            code, report = invoke("linked_pull_recovery.py", linked, "--slot", "pending", "--identify-operation")
            if inspect_refusal:
                assert code == 1 and inspect_refusal in report["reason"], report
            else:
                state = "published" if published else "pending"
                assert code == 0 and report["state"] == report["operation"]["state"] == state, report
                if advanced_tracker:
                    assert report["operation"]["expected_tracker"] == tracker, report
        if not inspect_refusal:
            expected_files = added or [leaf]
            assert report["operation"]["files"] == expected_files
        published_checkout = snapshot([live_path, index_path])
        operation = report.get("operation", {}).get("id", "")
        previous_admin = set(admin.rglob("*"))
        protected = snapshot(previous_admin | {linked / leaf, primary / ".git/index", primary / leaf})
        refs = run_git(primary, "show-ref")
        if case == "resume":
            for tool, flags in (("linked_pull_apply.py", ("--resume", "--tracker", TRACKER)), ("linked_pull_rollback.py", ())):
                other_id = ("f" if operation[-1] != "f" else "e") * 64
                code, verdict = invoke(tool, linked, "--expect-old", old, "--expect-incoming", new,
                                       "--expect-operation-id", other_id, *flags)
                assert code == 1 and verdict["reason"] == "pending journal changed since inspection", verdict
            assert set(admin.rglob("*")) == previous_admin and snapshot(protected) == protected
        if case == "finalize":
            other_id = ("f" if operation[-1] != "f" else "e") * 64
            code, verdict = invoke("linked_pull_finalize.py", linked, "--expect-old", old, "--expect-incoming", new,
                                   "--expect-operation-id", other_id)
            assert code == 1 and verdict["reason"] == "pending journal changed since inspection", verdict
            assert set(admin.rglob("*")) == previous_admin and snapshot(protected) == protected
        want = {"resume": "Resumed and completed", "rollback": "Rolled back the linked Pull",
                "missing-grant": "grants are required", "late-disk": "Linked Pull recovery refused",
                "late-open": "Close the affected file", "finalize": "Finalized the published linked Pull",
                "finalize-open": "Finalized the published linked Pull",
                "finalize-late-disk": "Linked Pull recovery refused", "finalize-missing-grant": "grants are required",
                "archive-drift": "Archived the verified linked Pull publication",
                "archive-settled": "Archived the verified linked Pull publication",
                "archive-reflogs": "Archived the verified linked Pull publication",
                "tracker-advanced": "Finalized the published linked Pull",
                "tracker-stale": "the recorded branch or tracker has changed"}
        for name in DIRECTORY_ROLLBACKS:
            want[name] = "Retained checkout directory: levels"
        want["rollback-multi-directory"] += "\nRetained checkout directory: quests"
        prepare(linked, extension_dir, False)
        shutil.copytree(ROOT / "editor-addons" / ADDON, linked / "addons" / ADDON)
        (linked / "project.godot").write_text(PROJECT)
        (linked / "addons/probe/probe.gd").write_text(PROBE)
        (linked / "cases.json").write_text(json.dumps({
            "case": case, "operation": operation, "leaf": added[0] if added else leaf, "old": old, "new": new, "want": want.get(case, ""),
            "archive_only": archive_only, "inspect_refusal": inspect_refusal, "expected_tracker": tracker,
            "tracker_ref": TRACKER,
        }))
        tools = root / "trusted $tools"
        tools.mkdir()
        for name in ("linked_pull_apply.py", "linked_pull_recovery.py", "linked_pull_rollback.py", "linked_pull_finalize.py"):
            shutil.copy2(ROOT / name, tools / name)
        launch = {"GODOT_KOTLIN_LINKED_PULL_PYTHON": str(Path(sys.executable).resolve()),
                  "GODOT_KOTLIN_LINKED_PULL_TOOL": str(tools / "linked_pull_apply.py")}
        if case not in ("missing-grant", "finalize-missing-grant"):
            launch["GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT"] = str(linked)
        result = run(engine, linked, "--editor", write=True, launch_options=launch)["output"]
        assert f"VCS_PENDING_ACTION_CASE name={case} undo=true cleaned=true ok=true" in result
        assert "ERROR:" not in result
        primary_paths = {path: value for path, value in protected.items() if path.is_relative_to(primary / ".git") and
                         not path.is_relative_to(admin) and path != primary / ".git"}
        assert snapshot(primary_paths) == primary_paths
        assert (primary / leaf).read_bytes() == original
        if case in MUTATING:
            slot = admin / ("kotlin-pull-rolled-back" if case in DIRECTORY_ROLLBACKS or case == "rollback" else "kotlin-pull-completed")
            assert slot.is_dir() and not (admin / "kotlin-pull-pending").exists()
            assert not (admin / "index.lock").exists()
            if case == "resume":
                refs = refs.replace(f"{old} {BRANCH}", f"{new} {BRANCH}")
                assert (slot / "swap-file").read_bytes() == original
            elif case in DIRECTORY_ROLLBACKS:
                retained = linked / ("levels/inner" if case == "rollback-nested-directory" else "levels")
                assert retained.is_dir() and not list(retained.iterdir())
                receipt = json.loads((slot / "directory-retained.json").read_text())
                if case == "rollback-multi-directory":
                    assert (linked / "quests").is_dir() and not list((linked / "quests").iterdir())
                    assert receipt["directories"] == ["levels", "quests"]
                elif case in ("rollback-partial-directories", "rollback-nested-directory"):
                    assert not (linked / "quests").exists() and receipt["directories"] == ["levels"]
            elif published:
                # git diff can refresh the index; check the editor's effects first.
                current = snapshot(published_checkout)
                assert current == published_checkout, [
                    (path.name, current[path][0], old[0], current[path][1] == old[1])
                    for path, old in published_checkout.items() if current[path] != old
                ]
                assert (slot / "swap-file").read_bytes() == original
            else:
                assert (linked / leaf).read_bytes() == original
            if not archive_only:
                assert run_git(linked, "diff", "--name-only") == ""
        else:
            assert set(admin.rglob("*")) == previous_admin
            if case in ("late-disk", "finalize-late-disk"):
                protected.pop(linked / leaf)
                assert (linked / leaf).read_bytes() == b"late disk edit\n"
            assert snapshot(protected) == protected
        if case == "tracker-stale":
            refs = refs.replace(f"{tracker} {TRACKER}", f"{new} {TRACKER}")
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
    print(f"VCS_PENDING_ACTION_RESULT cases={len(cases)} failures=0")


if __name__ == "__main__":
    main()
