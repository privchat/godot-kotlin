@tool
extends "res://addons/scalars/inherited.gd"


func _frames() -> void:
	for frame in 4:
		await get_tree().process_frame


func _observe(step: String, path: String) -> void:
	await _frames()
	var value: Node = target.get("body")
	var actual := str(target.get_path_to(value)) if value else "none"
	var expected: Node = null if path == "none" else target.get_node(path)
	var ok := actual == path and is_same(value, expected)
	ok = ok and target.call("kotlin_body") == ("Anchor" if expected else "none")
	ok = ok and target.property_can_revert("body") and target.property_get_revert("body") == null
	ok = ok and target.get_node("Unit").get("body") == target.get_node("Unit/First/Anchor")
	ok = ok and target.get_node("Pinned").get("body") == target.get_node("Pinned/Third/Anchor")
	print("SCALAR key=body step=", step, " path=", actual, " ok=", ok)
	_check(ok, step)


func _run() -> void:
	await _frames()
	EditorInterface.open_scene_from_path("res://derived.tscn")
	await _frames()
	target = EditorInterface.get_edited_scene_root()
	inspector = EditorInterface.get_inspector()
	EditorInterface.edit_node(target)
	await _frames()
	var manager := get_undo_redo()
	var id := manager.get_object_history_id(target)
	var history := manager.get_history_undo_redo(id)
	await _observe("loaded", "First/Anchor")
	_row("body").emit_changed("body", target.get_node("Second/Anchor"))
	await _observe("rebound", "Second/Anchor")
	manager.clear_history(id)
	if DisplayServer.get_name() == "headless":
		_row("body").emit_changed("body", null)
	else:
		await _snapshot("body", "override")
		await _press(_row("body"))
	await _observe("clicked", "none")
	await _snapshot("body", "base")
	_check(history.has_undo() and history.undo(), "undo")
	await _observe("undo", "Second/Anchor")
	_check(history.has_redo() and history.redo(), "redo")
	await _observe("redo", "none")
	_row("body").emit_changed("body", target.get_node("Unit/Third/Anchor"))
	await _observe("cross", "Unit/Third/Anchor")
	manager.clear_history(id)
	EditorInterface.save_scene_as("res://derived.tscn", DisplayServer.get_name() != "headless")
	await _frames()
	print("SCALAR_RESULT failures=", failures)
	get_tree().quit(0 if failures == 0 else 1)
