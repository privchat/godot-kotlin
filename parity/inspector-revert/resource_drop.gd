@tool
extends "res://addons/scalars/unique.gd"

var changes := 0


func _drop(step: String, data: Dictionary, accept: bool) -> void:
	var row := _row("icon")
	inspector.ensure_control_visible(row)
	await _frames()
	var picker := row.find_children("*", "EditorResourcePicker", true, false)[0] as EditorResourcePicker
	_check(picker.base_type == "Texture2D", "picker type")
	if step == "self":
		data.source_picker = picker.get_instance_id()
	if DisplayServer.get_name() == "headless":
		# Official control covers the write and persistence only.
		if accept:
			row.emit_changed("icon", data.resource)
		return
	var win := picker.get_window()
	var point := win.get_final_transform() * (picker.get_global_transform_with_canvas() * (picker.size / 2))
	var before := changes
	picker.force_drag(data, null)
	_check(win.gui_is_dragging(), "drag start")
	for event in [InputEventMouseMotion.new(), InputEventMouseButton.new()]:
		event.window_id = win.get_window_id()
		event.position = point
		event.global_position = point
		event.device = 512
		if event is InputEventMouseButton:
			event.button_index = MOUSE_BUTTON_LEFT
			event.pressed = false
		else:
			event.button_mask = MOUSE_BUTTON_MASK_LEFT
		Input.parse_input_event(event)
		Input.flush_buffered_events()
		await get_tree().process_frame
	await _frames()
	var success := win.gui_is_drag_successful()
	print("DROP step=", step, " success=", success, " changes=", changes - before, " active=", win.gui_is_dragging())
	_check(not win.gui_is_dragging() and success == accept and changes - before == int(accept), step)


func _run() -> void:
	await _frames()
	EditorInterface.open_scene_from_path("res://derived.tscn")
	await _frames()
	target = EditorInterface.get_edited_scene_root()
	peer = target.get_node("Unit")
	original = peer.get("icon")
	inspector = EditorInterface.get_inspector()
	EditorInterface.edit_node(target)
	await _frames()
	var manager := get_undo_redo()
	var id := manager.get_object_history_id(target)
	var history := manager.get_history_undo_redo(id)
	manager.clear_history(id)
	var picker := _row("icon").find_children("*", "EditorResourcePicker", true, false)[0] as EditorResourcePicker
	picker.resource_changed.connect(func(_value): changes += 1)
	var texture := original.duplicate(true) as GradientTexture2D
	texture.width = 64
	texture.gradient.set_color(0, Color.RED)
	await _observe("loaded", original)
	await _drop("wrong", {"type":"resource", "resource":LabelSettings.new()}, false)
	await _observe("wrong", original)
	await _drop("self", {"type":"resource", "resource":original}, false)
	await _observe("self", original)
	await _drop("multiple", {"type":"files", "files":PackedStringArray(["res://base.tscn", "res://derived.tscn"])}, false)
	await _observe("multiple", original)
	_check(not history.has_undo(), "invalid drag changed history")
	await _drop("replace", {"type":"resource", "resource":texture}, true)
	var assigned: GradientTexture2D = target.get("icon")
	_check(assigned != texture and assigned.gradient == texture.gradient, "Inspector copies outer resource")
	texture.width = 96
	print("DOMAIN copy=", assigned != texture, " shared=", assigned.gradient == texture.gradient, " source=", texture.width, " assigned=", assigned.width)
	await _observe("replace", assigned, true)
	_check(history.get_history_count() == 1, "one undo action")
	await _pixels("replace")
	_check(history.undo(), "undo")
	await _observe("undo", original)
	await _pixels("undo", Color.BLACK, Color.BLACK)
	_check(history.redo(), "redo")
	await _observe("redo", assigned, true)
	await _pixels("redo")
	manager.clear_history(id)
	EditorInterface.save_scene_as("res://derived.tscn", DisplayServer.get_name() != "headless")
	await _observe("saved", assigned, true)
	print("SCALAR_RESULT failures=", failures)
	get_tree().quit(0 if failures == 0 else 1)
