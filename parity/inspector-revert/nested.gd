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
	if OS.get_environment("SCALAR_NATIVE_PICKER") == "1":
		await _pick("Third/Anchor", true)
		_check(target.get("body") == target.get_node("First/Anchor"), "cancel preserved binding")
	await _pick("Second/Anchor")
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
	await _pick("Unit/Third/Anchor")
	await _observe("cross", "Unit/Third/Anchor")
	manager.clear_history(id)
	EditorInterface.save_scene_as("res://derived.tscn", DisplayServer.get_name() != "headless")
	await _frames()
	print("SCALAR_RESULT failures=", failures)
	get_tree().quit(0 if failures == 0 else 1)


func _point(control: Control, at: Vector2) -> void:
	var window := control.get_window()
	await _click_window_point(window, window.get_final_transform() * (control.get_global_transform_with_canvas() * at))


func _pick(path: String, cancel := false) -> void:
	if OS.get_environment("SCALAR_NATIVE_PICKER") != "1":
		_row("body").emit_changed("body", target.get_node(path))
		return
	var row := _row("body")
	inspector.ensure_control_visible(row)
	await _frames()
	var assign: Button
	for button in row.find_children("*", "Button", true, false):
		if button.is_visible_in_tree() and (button.text == "Anchor" or button.text.contains("Assign")):
			assign = button
	if assign == null:
		_check(false, "no assign button")
		return
	await _point(assign, assign.size / 2)
	await _frames()
	var dialog: ConfirmationDialog
	for child in row.find_children("*", "ConfirmationDialog", true, false):
		if child.visible and child.get_class() == "SceneTreeDialog":
			dialog = child
	if dialog == null or dialog.is_embedded() or dialog.has_focus():
		_check(false, "expected passive native node picker")
		return
	var tree: Tree
	for child in dialog.find_children("*", "Tree", true, false):
		if child.is_visible_in_tree():
			tree = child
	if tree == null or tree.get_root() == null:
		_check(false, "missing node tree")
		return
	var item := tree.get_root()
	var chosen: TreeItem
	var paths: Array[String] = []
	while item:
		if item.get_text(0) == "Anchor" and item.is_selectable(0):
			var candidate := str(item.get_metadata(0))
			paths.append(candidate)
			if candidate == path:
				chosen = item
		item = item.get_next_in_tree()
	print("PICKER choices=", paths)
	_check(paths == ["First/Anchor", "Second/Anchor", "Third/Anchor", "Unit/First/Anchor", "Unit/Second/Anchor", "Unit/Third/Anchor"], "editable tree")
	if not chosen:
		_check(false, "missing " + path)
		return
	chosen.uncollapse_tree()
	tree.scroll_to_item(chosen)
	await _frames()
	await _point(tree, tree.get_item_area_rect(chosen, 0).get_center())
	_check(tree.get_selected() == chosen and not dialog.has_focus(), "selected " + path)
	RenderingServer.force_draw(false)
	var image := dialog.get_texture().get_image()
	var file := ("kotlin" if KOTLIN else "csharp") + "-picker-" + path.replace("/", "-") + ".png"
	_check(image != null and image.save_png(OS.get_environment("SCALAR_OUTPUT").path_join(file)) == OK, file)
	var button := dialog.get_cancel_button() if cancel else dialog.get_ok_button()
	await _point(button, button.size / 2)
	await _frames()
	print("PICKER path=", path, " cancel=", cancel, " closed=", not dialog.visible)
	_check(not dialog.visible, "dialog closed")
