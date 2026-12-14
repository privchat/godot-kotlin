@tool
extends "res://addons/scalars/inherited.gd"

var edited := {"icon": "32x16", "settings": "21"}


func _frames() -> void:
	for frame in 4:
		await get_tree().process_frame


func _observe(key: String, step: String, expected: Variant) -> void:
	await _frames()
	var value: Variant = target.get(key)
	var can := target.property_can_revert(key)
	var answer: Variant = target.property_get_revert(key)
	var field: Variant = target.call("kotlin_" + key)
	var ok: bool = is_same(value, expected) and field == ("none" if expected == null else edited[key]) and can and answer == null
	print("SCALAR key=", key, " step=", step, " value=", str(value != null),
		" field=", var_to_str(field), " revert=", var_to_str(answer), " ok=", ok)
	_check(ok, key + "/" + step)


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
	if HOOKS == "nodes":
		edited["body"] = "First"
	for key in edited:
		if _row(key) == null:
			_check(false, key + " missing")
			continue
		manager.clear_history(id)
		var sibling: Object = target.get_node("Unit").get(key)
		var original: Object = sibling
		if key == "body":
			original = target.get_node("First")
			_check(sibling == target.get_node("Unit/First") and sibling != original, "local NodePath")
		_check(original != null, key + " inherited reference")
		await _observe(key, "loaded", original)
		if DisplayServer.get_name() == "headless":
			_row(key).emit_changed(key, null)
		else:
			await _snapshot(key, "override")
			await _press(_row(key))
		await _observe(key, "clicked", null)
		await _snapshot(key, "base")
		_check(history.has_undo() and history.undo(), key + " undo")
		await _observe(key, "undo", original)
		_check(history.has_redo() and history.redo(), key + " redo")
		await _observe(key, "redo", null)
		_check(target.get_node("Unit").get(key) == sibling, key + " untouched sibling")
		manager.clear_history(id)
		await _observe(key, "cleared", null)
	manager.clear_history(id)
	EditorInterface.save_scene_as("res://derived.tscn", DisplayServer.get_name() != "headless")
	await _frames()
	print("SCALAR_RESULT failures=", failures)
	get_tree().quit(0 if failures == 0 else 1)
