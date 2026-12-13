@tool
extends "res://addons/scalars/probe.gd"

const LIVE := @IS_TOOL@
const HOOKS := "@HOOKS@"
const BASE := {"lives": 17 if HOOKS == "both" else (0 if HOOKS == "predicate" else 12), "stance": 2}
const OVERRIDE := {"lives": 27, "stance": 0}


func _snapshot(key: String, stage: String) -> void:
	if DisplayServer.get_name() == "headless":
		return
	var control := _row(key)
	inspector.ensure_control_visible(control)
	await _frames()
	RenderingServer.force_draw(false)
	var image := control.get_viewport().get_texture().get_image()
	var area := Rect2i(control.get_global_transform_with_canvas() * Rect2(Vector2.ZERO, control.size))
	var prefix := "kotlin" if KOTLIN else "csharp"
	var file := "%s-%s-%s-%s.png" % [prefix, target.name, key, stage]
	_check(image != null and Rect2i(Vector2i.ZERO, image.get_size()).encloses(area)
		and image.get_region(area).save_png(OS.get_environment("SCALAR_OUTPUT").path_join(file)) == OK, file)


func _exercise_property(key: String) -> void:
	var manager := get_undo_redo()
	var id := manager.get_object_history_id(target)
	manager.clear_history(id)
	var history := manager.get_history_undo_redo(id)
	var role := str(target.name) + "_"
	_check(target.get_script().get_property_default_value(key) == DEFAULTS[key], role + "default")
	await _state(key, OVERRIDE[key], false, role + "loaded")
	var written: int = INPUT[key]
	if LIVE:
		written = OVERRIDE[key] if KOTLIN else (0 if key == "lives" else 3)
		target.set(key, INPUT[key])
		var field: String = target.call("kotlin_" + key)
		var expected := str(written) if key == "lives" or written == 3 else "IDLE"
		_check(target.get(key) == written and field == expected, role + "direct")
		print("DIRECT ", role, key, " value=", target.get(key), " field=", field,
			" can=", target.property_can_revert(key), " default=", target.property_get_revert(key))
		target.set(key, OVERRIDE[key])
	_row(key).emit_changed(key, INPUT[key])
	await _state(key, written, not LIVE, role + "invalid")
	_check(history.has_undo() and history.undo(), role + "undo")
	await _state(key, OVERRIDE[key], false, role + "undo")
	_check(history.has_redo() and history.redo(), role + "redo")
	await _state(key, written, not LIVE, role + "redo")
	if HOOKS == "predicate" and key == "lives":
		# Keep the pre-click value distinct from C#'s zero conversion of nil.
		written = OVERRIDE[key]
		_row(key).emit_changed(key, written)
		await _frames()
		_check(target.get(key) == written, role + "before revert")
	manager.clear_history(id)
	if DisplayServer.get_name() == "headless":
		# The headless editor has no mouse hit testing. Use a normal property
		# change here and reserve native revert assertions for the window.
		_row(key).emit_changed(key, BASE[key])
	else:
		await _snapshot(key, "override")
		await _press(_row(key))
	await _state(key, BASE[key], false, role + "base")
	await _snapshot(key, "base")
	_check(history.has_undo() and history.undo(), role + "restore undo")
	await _state(key, written, not LIVE, role + "restore_undo")
	_check(history.has_redo() and history.redo(), role + "restore redo")
	await _state(key, BASE[key], false, role + "restore_redo")
	manager.clear_history(id)


func _run() -> void:
	await _frames()
	EditorInterface.open_scene_from_path("res://derived.tscn")
	await _frames()
	var root := EditorInterface.get_edited_scene_root()
	inspector = EditorInterface.get_inspector()
	for node in [root, root.get_node("Unit")]:
		target = node
		_check(target.get_script().is_tool() == LIVE, "tool flag")
		var previous := inspector.find_child("KotlinIntegerRange_lives", true, false)
		EditorInterface.edit_node(target)
		await _frames()
		if node != root:
			_check(not is_instance_valid(previous), "previous inspector still live")
		for key in BASE:
			await _exercise_property(key)
		_check(target.get("speed") == (41 if node == root else 42), "independent override")
	# The headless dummy renderer cannot read a texture for the editor thumbnail.
	EditorInterface.save_scene_as("res://derived.tscn", DisplayServer.get_name() != "headless")
	await _frames()
	print("SCALAR_RESULT failures=", failures)
	get_tree().quit(0 if failures == 0 else 1)
