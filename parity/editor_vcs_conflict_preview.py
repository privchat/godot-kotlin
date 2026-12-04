#!/usr/bin/env python3
"""Show the actual conflicted worktree file in the native Godot Git panel."""

import argparse
from pathlib import Path
import subprocess
import tempfile

from editor_vcs import ROOT, git, prepare, run

PROBE = r'''@tool
extends EditorPlugin

func _enter_tree() -> void:
	_run.call_deferred()

func _run() -> void:
	for frame in 12:
		await get_tree().process_frame
	var base := EditorInterface.get_base_control()
	var view: OptionButton
	for candidate in base.find_children("*", "OptionButton", true, false):
		if candidate.accessibility_name == "View:":
			view = candidate
	var cases := {
		"both 雪.txt": ["Common ancestor", "<<<<<<< HEAD", "Ours text", "Theirs text", ">>>>>>> fixture-other"],
		"add both.txt": ["<<<<<<< HEAD", "Ours addition", "Theirs addition", ">>>>>>> fixture-other"],
		"delete ours.txt": ["Delete ours ancestor", "Delete ours changed"],
		"delete theirs.txt": ["Delete theirs ancestor", "Delete theirs changed"],
		"edited to ancestor.txt": ["Ancestor resolution", "Ours changed"],
		"edited to ours.txt": ["Ours resolution", "Theirs resolution"]
	}
	var shown: Dictionary = {}
	var passed := view != null
	if view != null:
		for tree in base.find_children("*", "Tree", true, false):
			if tree.get_root() == null:
				continue
			for item in tree.get_root().get_children():
				if not item.has_meta(&"file_path"):
					continue
				var path: String = item.get_meta(&"file_path")
				if not cases.has(path) or shown.has(path):
					continue
				shown[path] = true
				item.select(0)
				tree.item_selected.emit()
				for mode in [0, 1]:
					view.select(mode)
					view.item_selected.emit(mode)
					var rendered := _diff_text(base, path)
					var correct := "@@" in rendered
					for content in cases[path]:
						correct = correct and content in rendered
					if path.begins_with("edited to "):
						correct = correct and "<<<<<<<" not in rendered and ">>>>>>>" not in rendered
					print("VCS_NATIVE_CONFLICT_VIEW path=", path, " mode=", mode, " rendered=", correct)
					if not correct:
						print("VCS_NATIVE_CONFLICT_RENDERED ", rendered.c_escape())
					passed = passed and correct
	var ok := passed and shown.size() == cases.size() and DisplayServer.get_name() == "headless"
	print("VCS_NATIVE_CONFLICT_PREVIEW files=", shown.size(), " ok=", ok)
	get_tree().quit(int(not ok))

func _diff_text(base: Control, path: String) -> String:
	for child in base.find_children("*", "RichTextLabel", true, false):
		var text: String = child.get_parsed_text()
		if text.begins_with("File: " + path):
			return text
	return ""
'''


def prepare_conflicts(project):
    git(project, "init", "-qb", "main")
    git(project, "config", "core.autocrlf", "false")
    git(project, "config", "merge.conflictStyle", "merge")
    identity = ("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid")
    both = project / "both 雪.txt"
    addition = project / "add both.txt"
    ours_deleted = project / "delete ours.txt"
    theirs_deleted = project / "delete theirs.txt"
    edited_to_base = project / "edited to ancestor.txt"
    edited_to_ours = project / "edited to ours.txt"
    edited_to_base.write_text("Ancestor resolution\n")
    both.write_text("Common ancestor\n")
    ours_deleted.write_text("Delete ours ancestor\n")
    theirs_deleted.write_text("Delete theirs ancestor\n")
    git(project, "add", "--", both.name, ours_deleted.name, theirs_deleted.name, edited_to_base.name)
    git(project, *identity, "commit", "-qm", "Common ancestor")
    git(project, "switch", "-qc", "fixture-other")
    both.write_text("Theirs text\n")
    addition.write_text("Theirs addition\n")
    ours_deleted.write_text("Delete ours changed\n")
    git(project, "rm", "--", theirs_deleted.name)
    edited_to_base.write_text("Theirs changed\n")
    edited_to_ours.write_text("Theirs resolution\n")
    git(project, "add", "--", both.name, addition.name, ours_deleted.name, edited_to_base.name, edited_to_ours.name)
    git(project, *identity, "commit", "-qm", "Theirs")
    git(project, "switch", "-q", "main")
    both.write_text("Ours text\n")
    addition.write_text("Ours addition\n")
    theirs_deleted.write_text("Delete theirs changed\n")
    git(project, "rm", "--", ours_deleted.name)
    edited_to_base.write_text("Ours changed\n")
    edited_to_ours.write_text("Ours resolution\n")
    git(project, "add", "--", both.name, addition.name, theirs_deleted.name, edited_to_base.name, edited_to_ours.name)
    git(project, *identity, "commit", "-qm", "Ours")
    try:
        git(project, *identity, "merge", "--no-edit", "fixture-other")
    except subprocess.CalledProcessError as error:
        if error.returncode != 1:
            raise
        print(error.stdout, end="")
    else:
        raise RuntimeError("The four conflicts were not created")
    # The author has edited both results, but neither resolution is staged yet.
    edited_to_base.write_text("Ancestor resolution\n")
    edited_to_ours.write_text("Ours resolution\n")
    assert len(git(project, "ls-files", "--unmerged").splitlines()) == 14
    return both, addition, ours_deleted, theirs_deleted, edited_to_base, edited_to_ours


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, default=ROOT / "tools/Godot.app/Contents/MacOS/Godot")
    parser.add_argument("--extension-dir", type=Path, default=ROOT / "test-project/addons/godot-kotlin")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="godot-native-vcs-conflicts-") as scratch:
        root = Path(scratch).resolve()
        (root / "home").mkdir()
        project = root / "project"
        prepare(project, args.extension_dir, False)
        (project / "addons/probe/probe.gd").write_text(PROBE)
        tracked = prepare_conflicts(project)
        admin = project / ".git"
        paths = (*tracked, admin / "index", admin / "HEAD", admin / "MERGE_HEAD",
                 admin / "refs/heads/main", admin / "refs/heads/fixture-other")
        snapshot = {path: path.read_bytes() for path in paths}
        try:
            result = run(args.engine, project, "--editor", "--disable-crash-handler",
                         "--dap-port", "0", "--lsp-port", "0")
        finally:
            assert all(path.read_bytes() == before for path, before in snapshot.items())
            assert not list(admin.rglob("*.lock"))
        assert "VCS_NATIVE_CONFLICT_PREVIEW files=6 ok=true" in result["output"]
        assert "KotlinGitStatus factory: allocated=1 freed=1 live=0" in result["output"]
        assert "ERROR:" not in result["output"]
        print("VCS_NATIVE_CONFLICT_STATE worktree=true index=true refs=true merge_head=true")


if __name__ == "__main__":
    raise SystemExit(main())
