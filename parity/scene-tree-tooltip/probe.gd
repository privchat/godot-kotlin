@tool
extends EditorPlugin


func _enter_tree() -> void:
	_run.call_deferred()


func _until(test: Callable, milliseconds: int) -> bool:
	var deadline := Time.get_ticks_msec() + milliseconds
	while Time.get_ticks_msec() < deadline:
		if test.call():
			return true
		await get_tree().process_frame
	return false


func _row(branch: TreeItem, title: String) -> TreeItem:
	if branch == null:
		return null
	if branch.get_text(0) == title:
		return branch
	for child in branch.get_children():
		var found := _row(child, title)
		if found:
			return found
	return null


func _tree() -> Tree:
	for pane in EditorInterface.get_base_control().find_children("*", "SceneTreeEditor", true, false):
		for tree in pane.find_children("*", "Tree", true, false):
			if tree.is_visible_in_tree() and _row(tree.get_root(), "HoverTarget"):
				return tree
	return null


func _popup(content: String) -> PopupPanel:
	for popup in get_tree().root.find_children("*", "PopupPanel", true, false):
		if not popup.visible or popup.is_queued_for_deletion():
			continue
		for label in popup.find_children("*", "Label", true, false):
			if label.theme_type_variation == &"TooltipLabel" and label.text.contains(content):
				return popup
	return null


func _move(window: Window, point: Vector2) -> void:
	var event := InputEventMouseMotion.new()
	event.device = 512
	event.window_id = window.get_window_id()
	event.position = window.get_final_transform() * point
	event.global_position = event.position
	Input.parse_input_event(event)
	Input.flush_buffered_events()


func _shot(popup: PopupPanel, file: String) -> bool:
	var image := popup.get_texture().get_image()
	return image != null and not image.is_empty() and image.save_png(OS.get_environment("SCENE_TOOLTIP_LOGS").path_join(file)) == OK


func _shot_root(window: Window) -> void:
	var image := window.get_texture().get_image()
	if image and not image.is_empty():
		image.save_png(OS.get_environment("SCENE_TOOLTIP_LOGS").path_join("diagnostic.png"))


func _run() -> void:
	EditorInterface.open_scene_from_path("res://hover.tscn")
	if not await _until(func() -> bool: return _tree() != null, 6000):
		print("SCENE_TOOLTIP scene_tree=false")
		get_tree().quit(1)
		return
	await get_tree().create_timer(0.7).timeout
	var tree := _tree()
	var item := _row(tree.get_root(), "HoverTarget")
	tree.scroll_to_item(item)
	await get_tree().process_frame
	await get_tree().process_frame
	var point := tree.get_item_area_rect(item, 0).position + Vector2(48, 10)
	var window := tree.get_window()
	_move(window, tree.get_global_transform_with_canvas() * point)
	var shown := await _until(func() -> bool: return _popup("Initial scene description") != null, 1600)
	if not shown:
		_move(window, tree.get_global_transform_with_canvas() * (point + Vector2(1, 0)))
		shown = await _until(func() -> bool: return _popup("Initial scene description") != null, 1800)
	var first := _popup("Initial scene description")
	if not shown:
		var hovered := window.gui_get_hovered_control()
		print("SCENE_TOOLTIP_DIAG rect=", tree.get_item_area_rect(item, 0), " point=", point,
			" queried=", tree.get_tooltip(point).replace("\n", "|"), " viewport_mouse=", window.get_mouse_position(),
			" hovered=", hovered.get_path() if hovered else "none")
		print("SCENE_TOOLTIP_DIAG tree=", tree.get_path(), " global=", tree.get_global_rect(),
			" window=", window.get_path(), " viewport=", window.get_visible_rect())
		_shot_root(window)
		for label in get_tree().root.find_children("*", "Label", true, false):
			if label.theme_type_variation == &"TooltipLabel":
				print("SCENE_TOOLTIP_DIAG popup=", label.text.replace("\n", "|"))

	var native := shown and not first.is_embedded() and not first.has_focus() and first.get_window_id() != window.get_window_id()
	await get_tree().create_timer(0.15).timeout
	var captured := shown and _shot(first, "before.png")
	var stationary := window.get_mouse_position()
	var scene := EditorInterface.get_edited_scene_root()
	var target := scene.get_node("HoverTarget")
	target.editor_description = "Updated scene description"
	var row_updated := await _until(func() -> bool: return item.get_tooltip_text(0).contains("Updated scene description"), 2200)
	var refreshed := await _until(func() -> bool: return _popup("Updated scene description") != null, 1000)
	var old_gone := _popup("Initial scene description") == null
	var stationary_after_edit := stationary == window.get_mouse_position()
	print("SCENE_TOOLTIP shown=", shown, " native=", native, " captured=", captured,
		" row_updated=", row_updated, " refreshed=", refreshed, " old_gone=", old_gone, " stationary=", stationary_after_edit)
	var common := shown and native and captured and row_updated and stationary_after_edit
	if "--expect-stale" in OS.get_cmdline_user_args():
		var legacy_sibling := scene.get_node("OtherTarget")
		legacy_sibling.editor_description = "Legacy queued sibling"
		target.editor_description = "Legacy queued target"
		await get_tree().create_timer(1.0).timeout
		var legacy_item := _row(tree.get_root(), "OtherTarget")
		var target_applied := item.get_tooltip_text(0).contains("Legacy queued target")
		var sibling_applied := legacy_item.get_tooltip_text(0).contains("Legacy queued sibling")
		print("SCENE_TOOLTIP_LEGACY_BATCH target_applied=", target_applied, " sibling_applied=", sibling_applied)
		get_tree().quit(0 if common and not refreshed and not old_gone and target_applied and not sibling_applied else 1)
		return
	if not common or not refreshed or not old_gone:
		get_tree().quit(1)
		return
	var after := _popup("Updated scene description")
	var replacement_native := not after.is_embedded() and not after.has_focus()
	await get_tree().create_timer(0.15).timeout
	var after_captured := _shot(after, "after.png")

	var sibling := scene.get_node("OtherTarget")
	target.editor_description = "Intermediate scene description"
	sibling.editor_description = "Other batched description"
	target.editor_description = "Final batched description"
	var other_item := _row(tree.get_root(), "OtherTarget")
	var rows := await _until(func() -> bool:
		return item.get_tooltip_text(0).contains("Final batched description") and other_item.get_tooltip_text(0).contains("Other batched description"), 2000)
	var latest := await _until(func() -> bool: return _popup("Final batched description") != null, 2000)
	var intermediate_gone := _popup("Intermediate scene description") == null
	var batch_captured := false
	if latest:
		await get_tree().create_timer(0.15).timeout
		batch_captured = _shot(_popup("Final batched description"), "batched.png")
	print("SCENE_TOOLTIP_BATCH both_rows=", rows, " latest=", latest, " intermediate_gone=", intermediate_gone,
		" captured=", batch_captured, " stationary=", stationary == window.get_mouse_position())

	target.editor_description = "Pending deleted description"
	target.free()
	var removed := await _until(func() -> bool: return _row(tree.get_root(), "HoverTarget") == null, 2000)
	await get_tree().create_timer(0.7).timeout
	var no_deleted_tip := _popup("Final batched description") == null and _popup("Pending deleted description") == null
	var remaining_row := _row(tree.get_root(), "OtherTarget")
	var remaining := remaining_row != null and remaining_row.get_tooltip_text(0).contains("Other batched description")
	var removed_stationary := stationary == window.get_mouse_position()
	print("SCENE_TOOLTIP_DELETE removed=", removed, " no_deleted_tip=", no_deleted_tip,
		" remaining=", remaining, " stationary=", removed_stationary)

	sibling.editor_description = "Pending old tab description"
	EditorInterface.open_scene_from_path("res://next.tscn")
	var switched := await _until(func() -> bool:
		var root := EditorInterface.get_edited_scene_root()
		return root != null and root.name == "NextScene", 2500)
	await get_tree().create_timer(0.7).timeout
	var no_old_tab_tip := _popup("Pending old tab description") == null and _popup("Other batched description") == null
	var passed := replacement_native and after_captured and rows and latest and intermediate_gone and batch_captured
	passed = passed and removed and no_deleted_tip and remaining and removed_stationary and switched and no_old_tab_tip
	print("SCENE_TOOLTIP_SWITCH new_scene=", switched, " no_old_tab_tip=", no_old_tab_tip,
		" native=", replacement_native, " captured=", after_captured, " passed=", passed)
	get_tree().quit(0 if passed else 1)
