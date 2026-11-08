#!/usr/bin/env python3
"""Compare the live Script Editor buffer with a disposable Git index, headlessly."""

import argparse
from pathlib import Path
import shutil
import tempfile

from editor_vcs import ROOT, git, prepare, run

ADDON = "kotlin-buffer-diff"
PROJECT = """config_version=5

[application]
config/name="Kotlin Git Buffer Diff Probe"

[editor_plugins]
enabled=PackedStringArray("res://addons/probe/plugin.cfg")
"""
PROBE = '''@tool
extends EditorPlugin

const ADDON := "kotlin-buffer-diff"
const LABEL := "Compare Script Buffer with Git Index"
const INDEXED := "extends Node\\n# indexed\\n"
const DISK := "extends Node\\n# disk\\n"
const BUFFER := "extends Node\\n# buffer\\n"

func _enter_tree() -> void:
	_run.call_deferred()

func _find_menu_action() -> Array:
	for child in EditorInterface.get_base_control().find_children("*", "PopupMenu", true, false):
		var menu := child as PopupMenu
		for index in menu.item_count:
			if menu.get_item_text(index) == LABEL:
				return [menu, index]
	return []

func _panel() -> TextEdit:
	return EditorInterface.get_base_control().find_child("KotlinGitBufferDiff", true, false) as TextEdit

func _compare() -> bool:
	var action := _find_menu_action()
	if action.is_empty():
		return false
	action[0].index_pressed.emit(action[1])
	return _panel() != null

func _run() -> void:
	for frame in 20:
		await get_tree().process_frame
	EditorInterface.set_plugin_enabled(ADDON, true)
	var opened: Script = load("res://tracked.gd")
	EditorInterface.edit_script(opened, 1, 0, true)
	for frame in 5:
		await get_tree().process_frame

	var scripts := EditorInterface.get_script_editor()
	var editor := scripts.get_current_editor()
	var code := editor.get_base_editor() as CodeEdit if editor != null else null
	var changed := false
	var clean := false
	var visible := false
	var unchanged := false
	if code != null:
		code.text = BUFFER
		if _compare():
			var expected := "res://tracked.gd\\n@@ -2,1 +2,1 @@\\n-# indexed\\n+# buffer"
			changed = _panel().text == expected and not _panel().editable
			visible = _panel().is_visible_in_tree()
			unchanged = code.text == BUFFER and FileAccess.get_file_as_string("res://tracked.gd") == DISK
		code.text = INDEXED
		clean = _compare() and _panel().text.ends_with("The buffer matches the Git index.")
		code.text = DISK
		code.tag_saved_version()
		scripts.close_file("res://tracked.gd")
	var absent := _compare() and _panel().text.begins_with("Open a project script")
	var previous := _panel()
	EditorInterface.set_plugin_enabled(ADDON, false)
	await get_tree().process_frame
	var removed := not is_instance_valid(previous) and _find_menu_action().is_empty()
	EditorInterface.set_plugin_enabled(ADDON, true)
	var repeated := _compare() and _panel() != null
	EditorInterface.set_plugin_enabled(ADDON, false)
	await get_tree().process_frame
	repeated = repeated and _panel() == null and _find_menu_action().is_empty()
	var ok := DisplayServer.get_name() == "headless" and changed and visible and clean and unchanged and absent and removed and repeated
	print("VCS_BUFFER_PANEL changed=", changed, " visible=", visible, " clean=", clean,
		" unchanged=", unchanged, " no_script=", absent, " removed=", removed, " repeated=", repeated, " ok=", ok)
	get_tree().quit(int(not ok))
'''


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--godot-app", type=Path, default=ROOT / "tools/Godot.app")
    parser.add_argument("--extension-dir", type=Path, default=ROOT / "test-project/addons/godot-kotlin")
    parser.add_argument("--evidence", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="kotlin-vcs-panel-") as temp:
        scratch = Path(temp)
        (scratch / "home").mkdir()
        (scratch / "_sc_").touch()
        app = scratch / "Godot.app"
        shutil.copytree(args.godot_app, app, symlinks=True)
        project = scratch / "project"
        prepare(project, args.extension_dir, False)
        shutil.copytree(ROOT / "editor-addons" / ADDON, project / "addons" / ADDON)
        (project / "project.godot").write_text(PROJECT)
        (project / "addons/probe/probe.gd").write_text(PROBE)
        file = project / "tracked.gd"
        indexed = "extends Node\n# indexed\n"
        disk = "extends Node\n# disk\n"
        git(project, "init", "-q")
        file.write_text(indexed)
        git(project, "add", "--", file.name)
        index = (project / ".git/index").read_bytes()
        file.write_text(disk)
        result = run(app / "Contents/MacOS/Godot", project, "--editor")
        if (project / ".git/index").read_bytes() != index or file.read_text() != disk:
            raise RuntimeError("The buffer comparison changed Git or the worktree")
    output = result["output"]
    marker = ("VCS_BUFFER_PANEL changed=true visible=true clean=true unchanged=true "
              "no_script=true removed=true repeated=true ok=true")
    if (marker not in output or "ERROR:" in output or "leaked at exit" in output or
            "KotlinGitStatus factory: allocated=2 freed=2 live=0" not in output):
        raise RuntimeError("Buffer panel probe failed")
    if args.evidence:
        args.evidence.write_text(output.rstrip() + f"\n[exit {result['exit']}]\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
