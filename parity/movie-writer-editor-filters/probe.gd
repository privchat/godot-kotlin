@tool
extends EditorPlugin

class TestWriter extends MovieWriter:
	func _get_supported_extensions() -> PackedStringArray:
		return PackedStringArray(["kcap", "kcap"])


func _enter_tree() -> void:
	_run.call_deferred()


func _frames(count: int) -> void:
	for index in count:
		await get_tree().process_frame


func _project_settings() -> Window:
	var root := get_tree().root
	for pressed in [true, false]:
		var event := InputEventKey.new()
		event.keycode = KEY_COMMA
		event.physical_keycode = KEY_COMMA
		event.meta_pressed = true
		event.shift_pressed = true
		event.pressed = pressed
		event.window_id = root.get_window_id()
		Input.parse_input_event(event)
		Input.flush_buffered_events()
		await _frames(2)
	for node in root.find_children("*", "ProjectSettingsEditor", true, false):
		if node.visible:
			return node
	return null


func _sample(label: String) -> PackedStringArray:
	var settings: Window = await _project_settings()
	if settings == null:
		push_error("Project Settings shortcut did not open the editor window")
		return []
	for control in settings.find_children("*", "LineEdit", true, false):
		if control.placeholder_text == "Filter Settings" and control.is_visible_in_tree():
			control.text = "Movie File"
			control.text_changed.emit(control.text)
			break
	await _frames(10)
	for tree in settings.find_children("*", "Tree", true, false):
		if not tree.is_visible_in_tree() or tree.get_root() == null:
			continue
		for group in tree.get_root().get_children():
			for section in group.get_children():
				if section.get_metadata(0) == "editor/movie_writer":
					section.select(0)
					tree.cell_selected.emit()
	await _frames(10)
	for property in settings.find_children("*", "EditorProperty", true, false):
		if not property.is_visible_in_tree() or not str(property.get_edited_property()).ends_with("movie_file"):
			continue
		for control in property.find_children("*", "Button", true, false):
			if not control.is_visible_in_tree() or control.accessibility_name != "Edit":
				continue
			control.pressed.emit()
			await _frames(10)
			for dialog in property.find_children("*", "EditorFileDialog", true, false):
				if not dialog.visible:
					continue
				var filters: PackedStringArray = dialog.filters
				print("MOVIE_FILTERS ", label, " ", JSON.stringify(Array(filters)), " visible=", dialog.visible)
				await RenderingServer.frame_post_draw
				var capture: Image = dialog.get_texture().get_image()
				var destination := OS.get_environment("MOVIE_FILTER_PROBE_OUTPUT").path_join(label + ".png")
				if capture == null or capture.is_empty() or capture.save_png(destination) != OK:
					push_error("Failed to capture the visible file picker")
				dialog.hide()
				settings.hide()
				await _frames(5)
				return filters
	settings.hide()
	push_error("Movie File property did not open a save dialog")
	return []


func _run() -> void:
	await _frames(40)
	EditorInterface.get_editor_settings().set_setting("interface/editor/appearance/use_native_file_dialogs", false)
	var initial: PackedStringArray = await _sample("initial")
	var writer := TestWriter.new()
	MovieWriter.add_writer(writer)
	var registered: PackedStringArray = await _sample("registered")
	var writer_handle := weakref(writer)
	writer.free()
	await _frames(4)
	var released: PackedStringArray = await _sample("released")
	var expected := initial.duplicate()
	expected.append("*.kcap")
	var ok := initial.has("*.avi") and not initial.has("*.kcap") and writer_handle.get_ref() == null
	expected.sort()
	registered.sort()
	ok = ok and expected == registered and initial == released
	print("MOVIE_FILTER_RESULT passed=", ok, " writer_released=", writer_handle.get_ref() == null)
	get_tree().quit(0 if ok else 1)
