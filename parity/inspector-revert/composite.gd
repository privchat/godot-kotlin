@tool
extends "res://addons/scalars/inherited.gd"

const MASKS := {
	"layoutBits": {"fill": 1, "expand": 2, "expandfill": 3},
	"usageBits": {"storage": 2, "noeditor": 2, "editor": 4, "default": 6}
}


func _frames() -> void:
	for frame in 6:
		await get_tree().process_frame


func _buttons(key: String) -> Dictionary:
	var result := {}
	for box in _row(key).find_children("*", "CheckBox", true, false):
		var caption: String = box.text.to_lower().replace("_", "").replace(" ", "")
		if caption in MASKS[key]:
			result[caption] = box
	return result


func _observe(key: String, step: String, expected: int) -> void:
	await _frames()
	var boxes := _buttons(key)
	var checked := PackedStringArray()
	var value: int = target.get(key)
	var field: int = target.call("kotlin_" + key)
	var ok := value == expected and field == expected
	for caption in MASKS[key]:
		var mask: int = MASKS[key][caption]
		if not boxes.has(caption):
			ok = false
			continue
		if boxes[caption].button_pressed:
			checked.append(caption)
		ok = ok and boxes[caption].button_pressed == ((expected & mask) == mask)
	print("SCALAR key=", key, " step=", step, " value=", value, " field=", field,
		" checked=", ",".join(checked), " ok=", ok)
	_check(ok, key + "/" + step)


func _toggle(key: String, caption: String, step: String) -> void:
	var button: CheckBox = _buttons(key).get(caption)
	if button == null:
		_check(false, key + " missing " + caption)
		return
	if DisplayServer.get_name() == "headless":
		button.button_pressed = not button.button_pressed
		button.pressed.emit()
		return
	inspector.ensure_control_visible(button)
	await _frames()
	var window := button.get_window()
	var rect := Rect2i(button.get_global_transform_with_canvas() * Rect2(Vector2.ZERO, button.size))
	RenderingServer.force_draw(false)
	var image := button.get_viewport().get_texture().get_image()
	var file := "%s-%s-%s.png" % ["kotlin" if KOTLIN else "csharp", key, step]
	_check(image != null and Rect2i(Vector2i.ZERO, image.get_size()).encloses(rect)
		and image.get_region(rect).save_png(OS.get_environment("SCALAR_OUTPUT").path_join(file)) == OK, file)
	print("CLICK ", key, " ", caption, " ", rect)
	var point := window.get_final_transform() * (button.get_global_transform_with_canvas() * (button.size / 2))
	await _click_window_point(window, point)


func _direction(step: String, expected: int) -> void:
	await _frames()
	var row := _row("directionMode")
	var options := row.find_children("*", "OptionButton", true, false)
	if options.size() != 1:
		_check(false, "enum option count")
		return
	var menu: OptionButton = options[0]
	var values := PackedInt64Array()
	var alias := ""
	for index in menu.item_count:
		var number: int = menu.get_item_metadata(index)
		values.append(number)
		if number == 1:
			alias = menu.get_item_text(index)
	var ok: bool = values == PackedInt64Array([0, 1, 2, 3, 4, 5]) and menu.selected == expected
	ok = ok and target.get("directionMode") == expected and target.call("kotlin_directionMode") == expected
	ok = ok and alias.replace("_", "").to_lower().contains("applicationlocale")
	if KOTLIN:
		ok = ok and alias.contains(", LOCALE")
	print("SCALAR key=directionMode step=", step, " value=", target.get("directionMode"),
		" alias=", alias, " choices=", values, " ok=", ok)
	_check(ok, "enum " + step)


func _run() -> void:
	await _frames()
	EditorInterface.open_scene_from_path("res://derived.tscn")
	await _frames()
	target = EditorInterface.get_edited_scene_root()
	inspector = EditorInterface.get_inspector()
	EditorInterface.edit_node(target)
	await _frames()
	_check(target.get_script().is_tool(), "live script")
	var manager := get_undo_redo()
	var id := manager.get_object_history_id(target)
	var history := manager.get_history_undo_redo(id)
	manager.clear_history(id)
	await _direction("loaded", 1)
	if DisplayServer.get_name() == "headless":
		_row("directionMode").emit_changed("directionMode", 0)
	else:
		await _snapshot("directionMode", "override")
		await _press(_row("directionMode"))
	await _direction("clicked", 0)
	await _snapshot("directionMode", "base")
	_check(history.has_undo() and history.undo(), "enum undo")
	await _direction("undo", 1)
	_check(history.has_redo() and history.redo(), "enum redo")
	await _direction("redo", 0)
	for key in MASKS:
		if _row(key) == null:
			_check(false, key + " missing")
			continue
		var layout: bool = key == "layoutBits"
		var composite := "expandfill" if layout else "default"
		var full := 3 if layout else 6
		var part := 2 if layout else 4
		manager.clear_history(id)
		await _observe(key, "loaded", full)
		await _toggle(key, "fill" if layout else "noeditor", "remove")
		await _observe(key, "remove", part)
		_check(history.has_undo() and history.undo(), key + " undo")
		await _observe(key, "undo", full)
		_check(history.has_redo() and history.redo(), key + " redo")
		await _observe(key, "redo", part)
		await _toggle(key, composite, "add")
		await _observe(key, "add", full)
		await _toggle(key, composite, "clear")
		await _observe(key, "clear", 0)
		await _toggle(key, "expand" if layout else "editor", "final")
		await _observe(key, "final", part)
	manager.clear_history(id)
	EditorInterface.save_scene_as("res://derived.tscn", DisplayServer.get_name() != "headless")
	await _frames()
	print("SCALAR_RESULT failures=", failures)
	get_tree().quit(0 if failures == 0 else 1)
