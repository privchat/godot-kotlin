@tool
extends EditorPlugin

const KOTLIN := @KOTLIN@
var failures := 0
var inspector: EditorInspector
var target: Node2D


func _enter_tree() -> void:
	_run.call_deferred()


func _frames() -> void:
	for i in 10:
		await get_tree().process_frame


func _check(ok: bool, stage: String) -> void:
	if not ok:
		failures += 1
		print("SLOTS_FAIL ", stage)


func _row(key: StringName) -> EditorProperty:
	for row in inspector.find_children("*", "EditorProperty", true, false):
		if row.get_edited_property() == key:
			return row
	return null


func _state(key: String, expect: Array, index: int, stage: String) -> void:
	await _frames()
	var warning := inspector.find_child("KotlinRequiredSlots_" + key, true, false) as Label
	var showing := warning != null and warning.is_visible_in_tree()
	var valid: bool = target.get(key) == expect and _row(key) != null
	if KOTLIN and key.begins_with("strict"):
		valid = valid and warning != null and showing == (index >= 0)
		if index >= 0:
			valid = valid and ("%s[%d]" % [key, index]) in warning.text
	else:
		valid = valid and warning == null
	print("SLOTS key=", key, " step=", stage, " size=", target.get(key).size(), " warning=", showing, " ok=", valid)
	_check(valid, stage)
	if showing and stage == "empty" and DisplayServer.get_name() != "headless":
		inspector.ensure_control_visible(warning)
		await _frames()
		RenderingServer.force_draw(false)
		var image := warning.get_viewport().get_texture().get_image()
		var rect := Rect2i(warning.get_global_transform_with_canvas() * Rect2(Vector2.ZERO, warning.size))
		print("SLOTS_RECT ", key, " ", rect)
		_check(image != null and Rect2i(Vector2i.ZERO, image.get_size()).encloses(rect)
			and image.get_region(rect).save_png(OS.get_environment("SLOTS_OUTPUT").path_join(key + ".png")) == OK, "visible label")


func _press(control: Button) -> void:
	inspector.ensure_control_visible(control)
	await _frames()
	var window := control.get_window()
	var _down := false
	var point := window.get_final_transform() * control.get_global_rect().get_center()
	for event in [InputEventMouseMotion.new(), InputEventMouseButton.new(), InputEventMouseButton.new()]:
		event.device = 512
		event.window_id = window.get_window_id()
		event.position = point
		event.global_position = point
		if event is InputEventMouseButton:
			event.button_index = MOUSE_BUTTON_LEFT
			event.pressed = not _down
			_down = event.pressed
			event.button_mask = MOUSE_BUTTON_MASK_LEFT if event.pressed else 0
		Input.parse_input_event(event)
		Input.flush_buffered_events()
		await get_tree().process_frame
	await _frames()


func _array_button(key: String, add: bool) -> Button:
	var row := _row(key)
	if row:
		for node in row.find_children("*", "Button", true, false):
			if node.is_visible_in_tree() and (node.text == "Add Element" if add else node.text.begins_with("Array[")):
				return node
	return null


func _click_case(key: String) -> void:
	var toggle := _array_button(key, false)
	if toggle == null:
		_check(false, "no array " + key)
		return
	if not _array_button(key, true):
		await _press(toggle)
	var add := _array_button(key, true)
	if not add:
		_check(false, "no add " + key)
		return
	var manager := get_undo_redo()
	var id := manager.get_object_history_id(target)
	manager.clear_history(id)
	var history := manager.get_history_undo_redo(id)
	await _press(add)
	await _state(key, [null], 0, "button")
	_check(history.has_undo() and history.undo(), "button undo")
	await _state(key, [], -1, "button_undo")
	_check(history.has_redo() and history.redo(), "button redo")
	await _state(key, [null], 0, "button_redo")
	_check(history.has_undo() and history.undo(), "button restore")
	await _state(key, [], -1, "button_restored")
	manager.clear_history(id)
	toggle = _array_button(key, false)
	if toggle and _array_button(key, true):
		await _press(toggle)


func _case(key: String, item: Object) -> void:
	var row := _row(key)
	if row == null:
		_check(false, key + " missing")
		return
	var manager := get_undo_redo()
	var id := manager.get_object_history_id(target)
	manager.clear_history(id)
	var history := manager.get_history_undo_redo(id)
	var empty: Array = target.get(key).duplicate()
	empty.assign([item, null, null])
	row.emit_changed(key, empty)
	await _state(key, empty, 1, "empty")
	_check(history.has_undo() and history.undo(), "undo")
	await _state(key, [], -1, "undo")
	_check(history.has_redo() and history.redo(), "redo")
	await _state(key, empty, 1, "redo")
	var fixed := empty.duplicate()
	fixed[1] = item
	_row(key).emit_changed(key, fixed)
	await _state(key, fixed, 2, "partial")
	fixed = fixed.duplicate()
	fixed[2] = item
	_row(key).emit_changed(key, fixed)
	await _state(key, fixed, -1, "filled")
	manager.clear_history(id)


func _save(path: String) -> void:
	var scene := PackedScene.new()
	_check(scene.pack(target) == OK and ResourceSaver.save(scene, path) == OK, path)


func _run() -> void:
	await _frames()
	EditorInterface.open_scene_from_path("res://slots.tscn")
	await _frames()
	target = EditorInterface.get_edited_scene_root()
	if not target or not target.get_script():
		print("SLOTS_FAIL mount")
		get_tree().quit(1)
		return
	@QUERY@
	inspector = EditorInterface.get_inspector()
	EditorInterface.edit_node(target)
	await _frames()
	if DisplayServer.get_name() != "headless":
		for key in ["looks", "strictLooks", "squad", "strictSquad"]:
			await _click_case(key)
	var item := LabelSettings.new()
	await _case("looks", item)
	await _case("strictLooks", item)
	await _case("squad", target.get_node("Child"))
	await _case("strictSquad", target.get_node("Child"))
	_save("res://filled.tscn")
	for key in ["looks", "strictLooks", "squad", "strictSquad"]:
		var values: Array = target.get(key).duplicate()
		values[1] = null
		_row(key).emit_changed(key, values)
	await _frames()
	_save("res://incomplete.tscn")
	var old := inspector.find_child("KotlinRequiredSlots_strictLooks", true, false)
	EditorInterface.edit_node(target.get_node("Child"))
	await _frames()
	_check(not is_instance_valid(old), "old control retained")
	print("SLOTS_RESULT failures=", failures)
	get_tree().quit(0 if failures == 0 else 1)
