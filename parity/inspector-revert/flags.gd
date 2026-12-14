@tool
extends "res://addons/scalars/inherited.gd"

var EDITED := {"loadError": ERR_BUSY, "imageFlags": 3}
var ZERO := {"loadError": 0, "imageFlags": 0}


func _frames() -> void:
	for frame in 4:
		await get_tree().process_frame


func _observe(key: String, step: String, expected: Variant) -> void:
	await _frames()
	var value: Variant = target.get(key)
	var can := target.property_can_revert(key)
	var answer: Variant = target.property_get_revert(key)
	var field: Variant = target.call("kotlin_" + key)
	var ok := is_same(value, expected) and is_same(field, expected) and can
	print("SCALAR key=", key, " step=", step, " value=", var_to_str(value),
		" field=", var_to_str(field), " revert=", var_to_str(answer), " ok=", ok)
	_check(ok, key + "/" + step)


func _test_mask(history: UndoRedo) -> void:
	var key := "imageFlags"
	var high := (1 << 61) | (1 << 40)
	target.set(key, high | 3)
	_check(target.get(key) == (high | 3), "setup bits")
	_row(key).update_property()
	await _frames()
	inspector.ensure_control_visible(_row(key))
	await _frames()
	var row := _row(key)
	var boxes := row.find_children("*", "CheckBox", true, false)
	_check(boxes.size() == 2, "flag count")
	if boxes.size() != 2:
		return
	var button: CheckBox = boxes[0]
	var caption := button.text
	_check(button.button_pressed and boxes[1].button_pressed, "initial flags")
	if DisplayServer.get_name() == "headless":
		button.button_pressed = false
		button.pressed.emit()
	else:
		var window := row.get_window()
		var point := window.get_final_transform() * (button.get_global_transform_with_canvas() * (button.size / 2))
		await _click_window_point(window, point)
	await _frames()
	var actual: int = target.get(key)
	print("FLAG_EDIT high=", high, " after=", actual, " label=", caption)
	_check(actual == (high | 2 if KOTLIN else 2), "high bit contract")
	_check(history.undo(), "flag undo")
	await _frames()
	print("FLAG_UNDO value=", target.get(key))
	_check(target.get(key) == (high | 3), "flag undo bits")
	_check(history.redo(), "flag redo")
	await _frames()
	_check(target.get(key) == actual, "flag redo bits")
	var packed := PackedScene.new()
	_check(packed.pack(target) == OK, "mask pack")
	var path := "user://edited-mask.tscn"
	_check(ResourceSaver.save(packed, path) == OK, "mask save")
	var disk := ResourceLoader.load(path, "PackedScene", ResourceLoader.CACHE_MODE_IGNORE) as PackedScene
	var restored := disk.instantiate()
	print("FLAG_DISK value=", restored.get(key), " field=", restored.call("kotlin_imageFlags"))
	_check(restored.get(key) == actual and restored.call("kotlin_imageFlags") == actual, "mask reload")
	restored.free()
	if KOTLIN:
		# A signed mask with only bit 63 set must survive turning a flag on.
		var sign_bit := -9223372036854775807 - 1
		target.set(key, sign_bit)
		_row(key).update_property()
		await _frames()
		row = _row(key)
		boxes = row.find_children("*", "CheckBox", true, false)
		button = boxes[0]
		row.read_only = true
		button.pressed.emit()
		_check(button.disabled and boxes[1].disabled and target.get(key) == sign_bit, "read-only mask")
		row.read_only = false
		_check(not button.disabled and not button.button_pressed, "mask re-enabled")
		if DisplayServer.get_name() == "headless":
			button.button_pressed = true
			button.pressed.emit()
		else:
			var view := row.get_window()
			await _click_window_point(view, view.get_final_transform() * (button.get_global_transform_with_canvas() * (button.size / 2)))
		await _frames()
		print("FLAG_SIGN value=", target.get(key))
		_check(target.get(key) == (sign_bit | 1), "enable bit with sign preserved")
	_row(key).emit_changed(key, 3)
	await _frames()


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
	for key in EDITED:
		if _row(key) == null:
			_check(false, key + " missing")
			continue
		if key == "imageFlags":
			await _test_mask(history)
		manager.clear_history(id)
		await _observe(key, "loaded", EDITED[key])
		if DisplayServer.get_name() == "headless":
			_row(key).emit_changed(key, ZERO[key])
		else:
			await _snapshot(key, "override")
			await _press(_row(key))
		await _observe(key, "clicked", ZERO[key])
		await _snapshot(key, "base")
		_check(history.has_undo() and history.undo(), key + " undo")
		await _observe(key, "undo", EDITED[key])
		_check(history.has_redo() and history.redo(), key + " redo")
		await _observe(key, "redo", ZERO[key])
	manager.clear_history(id)
	EditorInterface.save_scene_as("res://derived.tscn", DisplayServer.get_name() != "headless")
	await _frames()
	print("SCALAR_RESULT failures=", failures)
	get_tree().quit(0 if failures == 0 else 1)
