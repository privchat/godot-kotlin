@tool
extends "res://addons/scalars/unique.gd"

const ICON := "res://icon.tres"
var changes := 0


func _source(path: String) -> Vector2:
	var dock := EditorInterface.get_file_system_dock()
	dock.navigate_to_path(path)
	await _frames()
	for tree in dock.find_children("*", "Tree", true, false):
		var item: TreeItem = tree.get_selected()
		if tree.is_visible_in_tree() and item != null and item.get_metadata(0) == path:
			var at: Vector2 = tree.get_item_area_rect(item).get_center()
			_check(tree.get_item_at_position(at) == item, "tree hit")
			return tree.get_global_transform_with_canvas() * at
	for list in dock.find_children("*", "ItemList", true, false):
		if list.is_visible_in_tree():
			for index in list.get_selected_items():
				if list.get_item_metadata(index) == path:
					var at: Vector2 = list.get_item_rect(index).get_center()
					_check(list.get_item_at_position(at, true) == index, "file hit")
					return list.get_global_transform_with_canvas() * at
	return Vector2.INF


func _event(win: Window, point: Vector2, held: bool, button := false, delta := Vector2.ZERO) -> void:
	var event: InputEventMouse
	if button:
		var click := InputEventMouseButton.new()
		click.button_index = MOUSE_BUTTON_LEFT
		click.pressed = held
		event = click
	else:
		var motion := InputEventMouseMotion.new()
		motion.relative = delta
		event = motion
	event.device = 512
	event.window_id = win.get_window_id()
	event.position = point
	event.global_position = point
	event.button_mask = MOUSE_BUTTON_MASK_LEFT if held else 0
	Input.parse_input_event(event)
	Input.flush_buffered_events()
	await get_tree().process_frame


func _file_drag(path: String, accept: bool) -> void:
	var row := _row("icon")
	if DisplayServer.get_name() == "headless":
		if accept:
			row.emit_changed("icon", load(path))
		return
	inspector.ensure_control_visible(row)
	await _frames()
	var picker := row.find_children("*", "EditorResourcePicker", true, false)[0] as EditorResourcePicker
	var win := picker.get_window()
	var local := await _source(path)
	if not local.is_finite():
		_check(false, "no dock row for " + path)
		return
	var start := win.get_final_transform() * local
	var end := win.get_final_transform() * (picker.get_global_transform_with_canvas() * (picker.size / 2))
	var before := changes
	await _event(win, start, false)
	await _event(win, start, true, true)
	var delta := Vector2(24, 0)
	await _event(win, start + delta, true, false, delta)
	var payload: Variant = win.gui_get_drag_data()
	var files := PackedStringArray()
	if payload is Dictionary and payload.get("type") == "files":
		files = payload.files
	_check(win.gui_is_dragging() and files == PackedStringArray([path]), "dock payload " + path)
	await _event(win, end, true, false, end - start - delta)
	await _event(win, end, false, true)
	await _frames()
	var success := win.gui_is_drag_successful()
	print("FILE_DROP files=", files, " success=", success, " changes=", changes - before, " active=", win.gui_is_dragging())
	_check(not win.gui_is_dragging() and success == accept and changes - before == int(accept), path)


func _run() -> void:
	await _frames()
	while EditorInterface.get_resource_filesystem().is_scanning():
		await get_tree().process_frame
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
	await _observe("loaded", original)
	await _file_drag("res://wrong.tres", false)
	await _observe("wrong", original)
	_check(not history.has_undo(), "rejected drag changed history")
	await _file_drag(ICON, true)
	var texture: GradientTexture2D = target.get("icon")
	if texture == null or texture != load(ICON) or texture.resource_path != ICON:
		_check(false, "external texture identity")
		get_tree().quit(1)
		return
	await _observe("replace", texture, true)
	_check(history.get_history_count() == 1, "one undo action")
	await _pixels("replace")
	_check(history.undo(), "undo")
	await _observe("undo", original)
	await _pixels("undo", Color.BLACK, Color.BLACK)
	_check(history.redo(), "redo")
	await _observe("redo", texture, true)
	await _pixels("redo")
	manager.clear_history(id)
	EditorInterface.save_scene_as("res://derived.tscn", DisplayServer.get_name() != "headless")
	await _observe("saved", texture, true)
	print("SCALAR_RESULT failures=", failures)
	get_tree().quit(0 if failures == 0 else 1)
