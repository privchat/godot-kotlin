"""Exercise the installed Kotlin EditorPlugin on real unregistered project files."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile

from editor_tooling import ROOT, prepare_analysis_project

DRIVER = r'''@tool
extends EditorPlugin

func _enter_tree() -> void:
	test.call_deferred()

func test() -> void:
	for i in 10:
		await get_tree().process_frame
	var plugin = Engine.get_meta("godot_kotlin_plugin")
	var path := "res://scripts/Helper.kt"
	var ok := plugin != null and DisplayServer.get_name() == "headless"
	if ok:
		ok = not plugin.edit_helper_source("res://scripts/debug_store.kt") and not plugin.edit_helper_source("res://scripts/Link.kt")
		ok = ok and not plugin.edit_helper_source("res://scripts/../scripts/Helper.kt")
		print("HELPER refusals=", ok)
	if ok:
		EditorInterface.select_file(path)
		for i in 4:
			await get_tree().process_frame
		plugin._edit_selection()
		ok = plugin._source_window != null
		print("HELPER selection=", ok)
	if ok:
		var code := plugin._source_code as CodeEdit
		ok = code.editable and code.text == "val n = 1\n" and not plugin.edit_helper_source(path)
		code.text = "val n = 2\n"
		ok = ok and not plugin._get_unsaved_status("").is_empty()
		plugin._source_window.confirmed.emit()
		ok = ok and plugin._source_window == null and FileAccess.get_file_as_string(path) == "val n = 2\r\n"
		print("HELPER saved=", ok)
	await get_tree().process_frame
	if ok and plugin.edit_helper_source(path):
		plugin._source_code.text = "val n = 3\n"
		var file := FileAccess.open(path, FileAccess.WRITE)
		file.store_string("val n = 4\r\n")
		file.close()
		plugin._source_window.confirmed.emit()
		ok = plugin._source_window != null and plugin._source_code.text == "val n = 3\n" and not ResourceLoader.exists(path)
		print("HELPER conflict=", ok)
		var before := DirAccess.get_files_at("user://")
		plugin._save_external_data()
		var drafts := []
		for name in DirAccess.get_files_at("user://"):
			if name.begins_with("kotlin-draft-") and not before.has(name):
				drafts.append(FileAccess.get_file_as_string("user://" + name))
		ok = ok and drafts == ["val n = 3\n"] and plugin._source_window != null
		print("HELPER backup=", ok)
		plugin._source_window.get_cancel_button().pressed.emit()
		for i in 4:
			await get_tree().process_frame
		var prompt: ConfirmationDialog
		for child in plugin._source_window.get_children():
			if child is ConfirmationDialog:
				prompt = child
		ok = ok and plugin._source_window.visible and prompt is ConfirmationDialog and prompt.visible
		if ok:
			prompt.get_cancel_button().pressed.emit()
			for i in 4:
				await get_tree().process_frame
			ok = plugin._source_window.visible and plugin._source_code.text == "val n = 3\n"
		print("HELPER retained=", ok)
		plugin._release_helper()
		await get_tree().process_frame
		ok = ok and plugin.edit_helper_source("res://scripts/Empty.kt")
		if ok:
			plugin._source_code.text = ""
			plugin._source_window.get_ok_button().pressed.emit()
			ok = plugin._source_window == null and FileAccess.get_file_as_bytes("res://scripts/Empty.kt").is_empty()
		print("HELPER empty=", ok)
		await get_tree().process_frame
		ok = ok and plugin.edit_helper_source("res://scripts/Empty.kt")
		if ok:
			plugin._source_code.text = "val restored = 1"
			plugin._save_external_data()
			ok = plugin._source_window == null
		print("HELPER global_save=", ok)
	else:
		ok = false
	for i in 4:
		await get_tree().process_frame
	print("HELPER passed=", ok)
	get_tree().quit(0 if ok else 1)
'''


def main(log):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        app = root / "Godot.app"
        subprocess.run(["cp", "-cR", ROOT / "tools/Godot.app", app], check=True)
        (root / "_sc_").touch()
        project = root / "project"
        project.mkdir()
        prepare_analysis_project(project)
        cfg = project / "project.godot"
        cfg.write_text(cfg.read_text().replace("PackedStringArray(", 'PackedStringArray("res://addons/godot-kotlin/plugin.cfg", '))
        (project / "addons/kotlin-editor-probe/probe.gd").write_text(DRIVER)
        helper = project / "scripts/Helper.kt"
        helper.write_bytes(b"val n = 1\r\n")
        empty = helper.parent / "Empty.kt"
        empty.write_text("val gone = 1")
        helper.chmod(0o640)
        (helper.parent / "Link.kt").symlink_to(helper)
        cmd = [app / "Contents/MacOS/Godot", "--headless", "--editor", "--path", project, "--quit-after", "200"]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60,
                                env=dict(os.environ, HOME=str(root), CFFIXED_USER_HOME=str(root)))
        text = result.stdout + result.stderr
        log.parent.mkdir(exist_ok=True, parents=True)
        log.write_text(text + f"\n[exit {result.returncode}]\n")
        checks = [line for line in text.splitlines() if line.startswith("HELPER ")]
        print(checks)
        if (result.returncode or "ERROR:" in text or "leaked" in text or
                checks != [f"HELPER {key}=true" for key in ("refusals", "selection", "saved", "conflict", "backup", "retained", "empty", "global_save", "passed")]
                or len(list(root.rglob("kotlin-draft-*.txt"))) != 1
                or empty.read_bytes() != b"val restored = 1" or helper.read_bytes() != b"val n = 4\r\n" or helper.stat().st_mode & 0o777 != 0o640
                or list(helper.parent.glob("*.tmp-*"))):
            raise SystemExit(1)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
