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
		print("SCALAR_FAIL ", stage)


func _row(key: StringName) -> EditorProperty:
	for row in inspector.find_children("*", "EditorProperty", true, false):
		if row.get_edited_property() == key:
			return row
	return null


func _state(key: String, expect: int, invalid: bool, stage: String) -> void:
	await _frames()
	var warning := inspector.find_child("KotlinIntegerRange_" + key, true, false) as Label
	var showing := warning != null and warning.is_visible_in_tree()
	var valid: bool = target.get(key) == expect and _row(key) != null
	if KOTLIN and key != "count":
		valid = valid and warning != null and showing == invalid
		if invalid:
			valid = valid and ("%s = %d " % [key, expect]) in warning.text
	else:
		valid = valid and warning == null
	print("SCALAR key=", key, " step=", stage, " value=", target.get(key), " warning=", showing, " ok=", valid)
	_check(valid, key + " " + stage)
	if showing and stage == "write" and DisplayServer.get_name() != "headless":
		inspector.ensure_control_visible(warning)
		await _frames()
		RenderingServer.force_draw(false)
		var image := warning.get_viewport().get_texture().get_image()
		var rect := Rect2i(warning.get_global_transform_with_canvas() * Rect2(Vector2.ZERO, warning.size))
		print("SCALAR_RECT ", key, " ", rect)
		_check(image != null and Rect2i(Vector2i.ZERO, image.get_size()).encloses(rect)
			and image.get_region(rect).save_png(OS.get_environment("SCALAR_OUTPUT").path_join(key + ".png")) == OK, "visible label")


func _press(control: EditorProperty) -> void:
	inspector.ensure_control_visible(control)
	await _frames()
	var window := control.get_window()
	RenderingServer.force_draw(false)
	var left := control.size.x
	for child in control.get_children():
		if child is Control and child.visible and child.position.x > 0:
			left = minf(left, child.position.x)
	var icon := control.get_theme_icon("Reload", "EditorIcons")
	# Multi-row property editors draw the revert icon in the header.
	var local := Vector2(left - icon.get_width() * 0.75, minf(control.size.y / 2, icon.get_height() * 0.75))
	var point := window.get_final_transform() * (control.get_global_transform_with_canvas() * local)
	print("REVERT ", control.get_edited_property(), " local=", local, " left=", left, " size=", control.size)
	await _click_window_point(window, point)


func _click_window_point(window: Window, point: Vector2) -> void:
	var _down := false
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


const DEFAULTS := {"lives": 3, "speed": 10, "stance": 1, "count": 4}
const INPUT := {"lives": 4294967296, "speed": 101, "stance": 3, "count": 4294967296}
const CORRECTED := {"lives": -2147483648, "speed": 100, "stance": 2, "count": 4294967296}


func _case(key: String) -> void:
	var row := _row(key)
	if row == null:
		_check(false, key + " missing")
		return
	var manager := get_undo_redo()
	var id := manager.get_object_history_id(target)
	manager.clear_history(id)
	var history := manager.get_history_undo_redo(id)
	var invalid := key == "lives" or key == "stance"
	_check(target.get_script().get_property_default_value(key) == DEFAULTS[key], key + " default")
	await _state(key, DEFAULTS[key], false, "initial")
	row.emit_changed(key, INPUT[key])
	await _state(key, INPUT[key], invalid, "write")
	_check(history.has_undo() and history.undo(), "undo")
	await _state(key, DEFAULTS[key], false, "undo")
	_check(history.has_redo() and history.redo(), "redo")
	await _state(key, INPUT[key], invalid, "redo")
	if DisplayServer.get_name() != "headless":
		manager.clear_history(id)
		await _press(_row(key))
		await _state(key, DEFAULTS[key], false, "revert")
		_check(history.has_undo() and history.undo(), "revert undo")
		await _state(key, INPUT[key], invalid, "revert_undo")
		_check(history.has_redo() and history.redo(), "revert redo")
		await _state(key, DEFAULTS[key], false, "revert_redo")
		_check(history.has_undo() and history.undo(), "revert restore")
		await _frames()
	manager.clear_history(id)


func _save(path: String) -> void:
	var scene := PackedScene.new()
	_check(scene.pack(target) == OK and ResourceSaver.save(scene, path) == OK, path)


func _run() -> void:
	await _frames()
	EditorInterface.open_scene_from_path("res://scalars.tscn")
	await _frames()
	target = EditorInterface.get_edited_scene_root()
	if not target or not target.get_script():
		print("SCALAR_FAIL mount")
		get_tree().quit(1)
		return
	@QUERY@
	inspector = EditorInterface.get_inspector()
	EditorInterface.edit_node(target)
	await _frames()
	for key in DEFAULTS:
		await _case(key)
	_save("res://invalid.tscn")
	if DisplayServer.get_name() != "headless":
		for key in DEFAULTS:
			await _press(_row(key))
			await _state(key, DEFAULTS[key], false, "before_save")
		_save("res://reverted.tscn")
	for key in CORRECTED:
		_row(key).emit_changed(key, CORRECTED[key])
		await _state(key, CORRECTED[key], false, "corrected")
	_save("res://corrected.tscn")
	var old := inspector.find_child("KotlinIntegerRange_lives", true, false)
	EditorInterface.edit_node(target.get_node("Child"))
	await _frames()
	_check(not is_instance_valid(old), "old control retained")
	print("SCALAR_RESULT failures=", failures)
	get_tree().quit(0 if failures == 0 else 1)
