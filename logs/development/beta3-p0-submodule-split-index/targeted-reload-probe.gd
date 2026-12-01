@tool
extends EditorPlugin

func _enter_tree() -> void:
	_run.call_deferred()

func _store(path: String, contents: String) -> bool:
	var file := FileAccess.open(path, FileAccess.WRITE)
	if file == null:
		return false
	file.store_string(contents)
	file.close()
	return true

func _run() -> void:
	for i in range(15):
		await get_tree().process_frame
	var path := "res://scripts/kotlin_resource_picker_probe.kt"
	var reader_path := "res://reader.gd"
	var script := load(path) as Script
	var unrelated := load(reader_path) as Script
	if script == null or unrelated == null or not script.has_method(&"kotlin_compiled_source_digest"):
		get_tree().quit(2)
		return
	EditorInterface.edit_script(unrelated, -1, 0, false)
	var editor := EditorInterface.get_script_editor()
	var other_code := editor.get_current_editor().get_base_editor() as CodeEdit
	EditorInterface.edit_script(script, -1, 0, false)
	var target_tab := editor.get_current_editor()
	var target := target_tab.get_base_editor() as CodeEdit
	if target == null or other_code == null or target == other_code:
		get_tree().quit(3)
		return
	var original := target.text
	var incoming := original.replace("script=stale-source", "script=KotlinResourcePickerProbe")
	var earlier := other_code.text
	var target_time := FileAccess.get_modified_time(path)
	var reader_time := FileAccess.get_modified_time(reader_path)
	other_code.insert_text_at_caret("# redo witness")
	other_code.undo()
	if not other_code.has_redo() or other_code.text != earlier or incoming == original \
			or script.call(&"kotlin_compiled_source_digest", path) != incoming.sha256_text() \
			or not _store(path, incoming) or not _store(reader_path, earlier) \
			or FileAccess.get_modified_time(path) == target_time or FileAccess.get_modified_time(reader_path) == reader_time:
		get_tree().quit(4)
		return
	EditorInterface.edit_script(script, -1, 0, false)
	var targeted_unchanged := target.text == original
	print("VCS_KOTLIN_TARGETED_BUFFER buffer_old=", target.text == original,
		" buffer_new=", target.text == incoming, " script_old=", script.source_code == original,
		" script_new=", script.source_code == incoming)
	var redo_kept := other_code.has_redo()
	var saved_stamp_api := target_tab.has_method(&"tag_saved_version")
	editor.reload_open_files()
	var global_changed := target.text == incoming and script.source_code == incoming
	var global_lost_redo := not other_code.has_redo() and other_code.text == earlier
	var ok := targeted_unchanged and redo_kept and not saved_stamp_api and global_changed and global_lost_redo
	print("VCS_KOTLIN_TARGETED_RELOAD_BOUNDARY existing_tab_unchanged=", targeted_unchanged,
		" unrelated_redo_preserved=", redo_kept, " timestamp_setter=", saved_stamp_api,
		" global_reload_updated_target=", global_changed, " global_reload_lost_unrelated_redo=", global_lost_redo, " ok=", ok)
	target.tag_saved_version()
	other_code.tag_saved_version()
	var closed := editor.close_file(path) == OK and editor.close_file(reader_path) == OK
	await get_tree().process_frame
	await get_tree().process_frame
	print("VCS_KOTLIN_TARGETED_CLEANUP tabs_closed=", closed)
	get_tree().quit.call_deferred(int(not (ok and closed)))
