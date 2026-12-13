@tool
extends "res://addons/scalars/inherited.gd"

const EDITED := {"lives": 27, "count": 4294967296, "ratio": 2.5, "pace": 4.25, "armed": true,
	"speed": 41, "stance": 2, "label": "edited", "tag": &"changed"}
const ZERO := {"lives": 0, "count": 0, "ratio": 0.0, "pace": 0.0, "armed": false,
	"speed": 0, "stance": 0, "label": "", "tag": &""}


func _observe(key: String, step: String, expected: Variant) -> void:
	await _frames()
	var value: Variant = target.get(key)
	var can := target.property_can_revert(key)
	var answer: Variant = target.property_get_revert(key)
	var ok := typeof(value) == typeof(expected) and is_same(value, expected) and can
	print("SCALAR key=", key, " step=", step, " value=", var_to_str(value),
		" field=", target.call("kotlin_" + key), " revert=", var_to_str(answer), " ok=", ok)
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
	for key in EDITED:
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
