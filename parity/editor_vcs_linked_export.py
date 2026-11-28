#!/usr/bin/env python3
"""Export verified linked Pull archives through the Godot Tools menu."""

import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
from zipfile import ZipFile

from editor_vcs import ROOT, prepare, run
from editor_vcs_buffer_panel import ADDON, PROJECT

sys.path.insert(0, str(ROOT))
from parity.linked_pull_history_gc import prune
from parity.linked_pull_multi import LATE, OLD as MULTI_OLD, apply_cli as apply_multi, interrupt, prepare as multi_fixture
from parity.linked_pull_recovery import EDIT, LEAF, NEW, TRACKER, fixture, run_git, snapshot
from parity.linked_pull_retire import apply_crash, invoke, retirement
from parity.linked_pull_rollback import run_rollback

FILE = "godot-kotlin-retained-file.bin"
BUNDLE = "godot-kotlin-retained-files.zip"
INDEX = "godot-kotlin-retained-index.bin"
INDEX_CASES = ("sealed-index", "historical-index", "rolled-back-index", "index-existing-output", "pending-index")
CASES = ("sealed-single", "sealed-selected", "historical-bundle", "rolled-back", "private-required",
         "repo-destination", "no-view", "pending-partial", "pending-bundle", *INDEX_CASES)

PROBE = r'''@tool
extends EditorPlugin

const INSPECT := "Inspect Linked Git Pull Recovery"
const EXPORT := "Export Inspected Linked Pull Archive"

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

func _run() -> void:
	for frame in 15:
		await get_tree().process_frame
	EditorInterface.set_plugin_enabled("kotlin-buffer-diff", true)
	var facts: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://cases.json"))
	var base := EditorInterface.get_base_control()
	var inspect: ConfirmationDialog
	if facts.case != "no-view":
		_action(INSPECT, true)
		inspect = base.find_child("KotlinGitPullRecovery", true, false) as ConfirmationDialog
		var mode := inspect.find_child("KotlinGitPullRecoveryMode", true, false) as OptionButton
		var archive := inspect.find_child("KotlinGitPullRecoveryArchive", true, false) as LineEdit
		mode.select(int(facts.mode))
		mode.item_selected.emit(int(facts.mode))
		archive.text = str(facts.archive)
		inspect.get_ok_button().pressed.emit()
		await get_tree().process_frame
	var found := _action(EXPORT, true)
	var dialog := base.find_child("KotlinGitPullExport", true, false) as ConfirmationDialog
	var panel := base.find_child("KotlinGitBufferDiff", true, false) as TextEdit
	var ok := false
	var selection: OptionButton
	var directory: LineEdit
	if facts.case == "no-view":
		ok = dialog == null and "Inspect a completed" in panel.text
	elif dialog != null and str(facts.archive) in dialog.dialog_text:
		selection = dialog.find_child("KotlinGitPullExportSelection", true, false) as OptionButton
		directory = dialog.find_child("KotlinGitPullExportDirectory", true, false) as LineEdit
		var selected := -1
		if facts.case == "pending-partial" and selection.item_count != 1:
			get_tree().quit(2)
			return
		for index in selection.item_count:
			if selection.get_item_text(index) == str(facts.choice):
				selected = index
		if selected != -1:
			selection.select(selected)
			directory.text = str(facts.destination)
			dialog.get_ok_button().pressed.emit()
			panel = base.find_child("KotlinGitBufferDiff", true, false) as TextEdit
			ok = str(facts.expected) in panel.text
			if facts.has("digest"):
				ok = ok and str(facts.digest) in panel.text and str(facts.artifact) in panel.text
			if facts.case in ["historical-bundle", "pending-bundle"] and ok:
				print("VCS_ARCHIVE_EXPORT_BUNDLE ", panel.text)
			if facts.case == "sealed-single":
				await get_tree().process_frame
				_action(EXPORT, true)
				directory.text = str(facts.destination)
				dialog.get_ok_button().pressed.emit()
				ok = ok and "Linked Pull export refused" in panel.text and "File exists" in panel.text
	if not ok and panel != null:
		print("VCS_ARCHIVE_EXPORT_UNEXPECTED ", panel.text)
	EditorInterface.set_plugin_enabled("kotlin-buffer-diff", false)
	await get_tree().process_frame
	var cleaned := not _action(EXPORT) and not _action(INSPECT) and not is_instance_valid(dialog)
	cleaned = cleaned and not is_instance_valid(inspect) and not is_instance_valid(panel)
	cleaned = cleaned and not is_instance_valid(selection) and not is_instance_valid(directory)
	print("VCS_ARCHIVE_EXPORT_CASE name=", facts.case, " cleaned=", cleaned, " ok=", ok and cleaned)
	get_tree().quit(int(not (ok and cleaned)))
'''


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fixture_material(root, case, stack):
    if case in ("pending-partial", "pending-bundle"):
        full = case == "pending-bundle"
        primary, linked, admin, old, new, paths = multi_fixture(root, case)
        original = stack.enter_context((linked / paths[0]).open("ab"))
        interrupt(root, primary, admin, "apply", "unlocked" if full else "file-1")
        original.write(LATE)
        original.flush()
        first = MULTI_OLD[paths[0]] + LATE
        if full:
            run_git(linked, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                    "commit", "--allow-empty", "-qm", "later commit")
            run_git(linked, "update-ref", "-d", TRACKER)
            contents = {path: MULTI_OLD[path] for path in paths}
            contents[paths[0]] = first
            return primary, linked, admin, paths, 1, "All retained files as ZIP", contents, ""
        return primary, linked, admin, paths, 1, paths[0], first, ""
    if case in ("sealed-selected", "historical-bundle"):
        primary, linked, admin, old, new, paths = multi_fixture(root, "editor")
        original = stack.enter_context((linked / paths[-1]).open("r+b"))
        assert apply_multi(linked, old, new)[0] == 0
        original.seek(0)
        original.write(EDIT)
        original.truncate()
        original.flush()
        contents = {path: MULTI_OLD[path] for path in paths}
        contents[paths[-1]] = EDIT
        if case == "sealed-selected":
            return primary, linked, admin, paths, 2, paths[-1], contents[paths[-1]], ""
        status, result = retirement(linked, "completed", old, new)
        assert status == 0
        archive = result["archive_id"]
        assert retirement(linked, "completed", old, new, archive)[0] == 0
        return primary, linked, admin, paths, 5, "All retained files as ZIP", contents, archive
    primary, linked, admin, old, new = fixture(root)
    if case in INDEX_CASES:
        pending = admin / "kotlin-pull-pending"
        original = (admin / "index").read_bytes()
        if case == "pending-index":
            apply_crash(root, admin, "index")
            assert (pending / "swap-index").read_bytes() == original
            run_git(linked, "update-ref", "-d", TRACKER)
            return primary, linked, admin, (LEAF,), 1, "Retained Git index", original, ""
        if case == "rolled-back-index":
            apply_crash(root, admin, "index")
            incoming = (admin / "index").read_bytes()
            assert incoming.startswith(b"DIRC") and incoming != original
            assert run_rollback(linked, old, new)[0] == 0 and not pending.exists()
            return primary, linked, admin, (LEAF,), 3, "Retained Git index", incoming, ""
        apply_crash(root, admin, "completed")
        if case == "historical-index":
            status, result = retirement(linked, "completed", old, new)
            assert status == 0, result
            archive = result["archive_id"]
            assert retirement(linked, "completed", old, new, archive)[0] == 0
            prune(primary, linked, admin, old, new, both=True)
            status, report = invoke("linked_pull_recovery.py", linked, "--archive", archive)
            assert status == 0 and report["object_proof"] == "archived", report
            return primary, linked, admin, (LEAF,), 5, "Retained Git index", original, archive
        return primary, linked, admin, (LEAF,), 2, "Retained Git index", original, ""
    if case == "no-view":
        return primary, linked, admin, (LEAF,), 0, "", None, ""
    if case == "rolled-back":
        apply_crash(root, admin, "index")
        assert run_rollback(linked, old, new)[0] == 0
        return primary, linked, admin, (LEAF,), 3, LEAF, NEW, ""
    original = stack.enter_context((linked / LEAF).open("r+b"))
    apply_crash(root, admin, "completed")
    original.seek(0)
    original.write(EDIT)
    original.flush()
    return primary, linked, admin, (LEAF,), 2, LEAF, EDIT, ""


def check(case, engine, extension_dir):
    with tempfile.TemporaryDirectory(prefix="godot-editor-linked-export-") as work, ExitStack() as stack:
        root = Path(work).resolve()
        (root / "home").mkdir()
        primary, linked, admin, paths, mode, choice, expected_bytes, archive = fixture_material(root, case, stack)
        target = linked if case == "repo-destination" else root
        destination = target / 'output $literal "directory"'
        destination.mkdir(mode=0o755 if case == "private-required" else 0o700)
        if case == "index-existing-output":
            (destination / INDEX).write_bytes(b"keep the existing index output")
        if mode in (2, 3):
            slot = "completed" if mode == 2 else "rolled-back"
            code, report = invoke("linked_pull_recovery.py", linked, "--sealed-slot", slot)
            assert code == 0, report
            archive = report["archive_id"]
            if case == "sealed-single":
                different = slot + "-" + ("f" if archive[-1] != "f" else "e") * 64
                code, verdict = invoke("linked_pull_recovery.py", linked, "--sealed-slot", slot,
                                       "--expect-archive-id", different, "--copy-directory", str(destination))
                assert code == 1 and verdict["reason"] == "sealed archive changed since inspection"
                assert not list(destination.iterdir())
        if mode == 1:
            status, report = invoke("linked_pull_recovery.py", linked, "--pending-preimages")
            assert status == 0 and report["bundle_available"] == (case == "pending-bundle"), report
            assert report["index_available"] == (case in ("pending-index", "pending-bundle")), report
            archive = report["operation_id"]
            stale = ("f" if archive[0] != "f" else "e") * 64
            selection = ("--copy-index",) if case == "pending-index" else ("--file", paths[0])
            status, verdict = invoke("linked_pull_recovery.py", linked, "--pending-preimages",
                                     "--expect-operation-id", stale, *selection,
                                     "--copy-directory", str(destination))
            assert status == 1 and verdict["reason"] == "pending journal changed since inspection", verdict
            assert not list(destination.iterdir())
            if case == "pending-partial":
                status, verdict = invoke("linked_pull_recovery.py", linked, "--pending-preimages",
                                         "--expect-operation-id", archive, "--copy-index",
                                         "--copy-directory", str(destination))
                assert status == 1 and verdict["reason"] == "the original index inode is not parked", verdict
                assert not list(destination.iterdir())
        prepare(linked, extension_dir, False)
        shutil.copytree(ROOT / "editor-addons" / ADDON, linked / "addons" / ADDON)
        (linked / "project.godot").write_text(PROJECT)
        (linked / "addons/probe/probe.gd").write_text(PROBE)
        (linked / "cases.json").write_text(json.dumps({
            "case": case, "mode": mode, "archive": archive, "choice": choice, "destination": str(destination),
            "expected": "Linked Pull export refused" if case in ("private-required", "repo-destination", "index-existing-output")
                        else "Linked Pull export complete",
            **({"artifact": INDEX if case in INDEX_CASES else FILE, "digest": sha(expected_bytes)}
               if isinstance(expected_bytes, bytes) and case not in ("private-required", "repo-destination", "index-existing-output")
               else {}),
        }))
        tools = root / "trusted $tools"
        tools.mkdir()
        for name in ("linked_pull_apply.py", "linked_pull_recovery.py"):
            shutil.copy2(ROOT / name, tools / name)
        launch = {"GODOT_KOTLIN_LINKED_PULL_PYTHON": str(Path(sys.executable).resolve()),
                  "GODOT_KOTLIN_LINKED_PULL_TOOL": str(tools / "linked_pull_apply.py")}
        before = set(admin.rglob("*"))
        protected = snapshot(before | {linked / path for path in paths} | {primary / ".git/index"})
        refs = run_git(primary, "show-ref")
        result = run(engine, linked, "--editor", launch_options=launch)["output"]
        assert f"VCS_ARCHIVE_EXPORT_CASE name={case} cleaned=true ok=true" in result
        assert "ERROR:" not in result
        assert set(admin.rglob("*")) == before and snapshot(protected) == protected
        assert run_git(primary, "show-ref") == refs
        if case in ("historical-bundle", "pending-bundle"):
            assert sorted(path.name for path in destination.iterdir()) == [BUNDLE]
            with ZipFile(destination / BUNDLE) as bundle:
                assert {path: bundle.read(path) for path in bundle.namelist()} == expected_bytes
            assert sha((destination / BUNDLE).read_bytes()) in result
        elif case in ("sealed-single", "sealed-selected", "rolled-back", "pending-partial"):
            assert sorted(path.name for path in destination.iterdir()) == [FILE]
            assert (destination / FILE).read_bytes() == expected_bytes
        elif case == "index-existing-output":
            assert sorted(path.name for path in destination.iterdir()) == [INDEX]
            assert (destination / INDEX).read_bytes() == b"keep the existing index output"
        elif case in INDEX_CASES:
            assert sorted(path.name for path in destination.iterdir()) == [INDEX]
            assert (destination / INDEX).read_bytes() == expected_bytes
        else:
            assert not list(destination.iterdir())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, default=ROOT / "tools/Godot.app/Contents/MacOS/Godot")
    parser.add_argument("--extension-dir", type=Path, default=ROOT / "test-project/addons/godot-kotlin")
    parser.add_argument("--case", choices=CASES, action="append")
    args = parser.parse_args()
    cases = args.case or CASES
    for case in cases:
        check(case, args.engine, args.extension_dir)
    print(f"VCS_ARCHIVE_EXPORT_RESULT cases={len(cases)} failures=0")


if __name__ == "__main__":
    main()
