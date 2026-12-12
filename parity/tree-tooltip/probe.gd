extends SceneTree

const FIXTURE := "res://scripts/kotlin_tree_tooltip.kt"
const OUTSIDE := Vector2(440, 230)


func _initialize() -> void:
	_run.call_deferred()


func _move(point: Vector2) -> void:
	var event := InputEventMouseMotion.new()
	event.device = 512
	event.window_id = root.get_window_id()
	event.position = root.get_final_transform() * point
	event.global_position = event.position
	event.relative = Vector2(4, 4)
	Input.parse_input_event(event)
	Input.flush_buffered_events()


func _hover(tree: Tree, point: Vector2) -> void:
	_move(tree.get_global_transform_with_canvas() * point)


func _panel(tree: Tree) -> PopupPanel:
	for child in tree.get_children():
		if child is PopupPanel and child.visible and not child.is_queued_for_deletion():
			return child
	return null


func _text(tree: Tree) -> String:
	var panel := _panel(tree)
	var label := panel.get_child(0) as Label if panel and panel.get_child_count() else null
	return label.text if label else ""


func _wait_for(tree: Tree, expected: String) -> bool:
	var deadline := Time.get_ticks_msec() + 1400
	while Time.get_ticks_msec() < deadline:
		if _text(tree) == expected:
			return true
		await process_frame
	return false


func _shot(tree: Tree, file: String) -> bool:
	await create_timer(0.15).timeout
	var panel := _panel(tree)
	if not panel or not panel.get_texture():
		return false
	var image := panel.get_texture().get_image()
	return image != null and not image.is_empty() and image.save_png(OS.get_environment("TREE_TOOLTIP_LOGS").path_join(file)) == OK


func _button_point(tree: Tree, row: TreeItem) -> Vector2:
	var area := tree.get_item_area_rect(row, 1)
	for x in range(int(area.position.x), int(area.end.x)):
		var point := Vector2(x, area.get_center().y)
		if tree.get_button_id_at_position(point) == 17:
			return point
	return Vector2(-1, -1)


func _run() -> void:
	root.gui_embed_subwindows = false
	var script := load(FIXTURE) as Script
	var fixture := script.new() as Node if script and script.can_instantiate() else null
	if fixture == null:
		quit(1)
		return
	root.add_child(fixture)
	var tree := Tree.new()
	tree.position = Vector2(20, 20)
	tree.size = Vector2(320, 175)
	tree.columns = 2
	tree.hide_root = true
	tree.column_titles_visible = true
	tree.set_column_title(0, "Quest")
	tree.set_column_title(1, "Progress")
	tree.set_column_title_tooltip_text(1, "Original column details")
	root.add_child(tree)
	var hidden_root := tree.create_item()
	var parent := tree.create_item(hidden_root)
	parent.set_text(0, "Chapter")
	parent.set_text(1, "Chapter status")
	var entry := tree.create_item(parent)
	entry.set_text(0, "Find the caravan")
	entry.set_text(1, "Status")
	entry.set_tooltip_text(1, "Original status details")
	var icon := Image.create_empty(18, 18, false, Image.FORMAT_RGBA8)
	icon.fill(Color.ORANGE)
	entry.add_button(1, ImageTexture.create_from_image(icon), 17, false, "Original row action")
	var next := tree.create_item(hidden_root)
	next.set_text(0, "Next chapter")
	next.set_text(1, "Next quest status")
	var trailing := tree.create_item(hidden_root)
	trailing.set_text(0, "Afterward")
	trailing.set_text(1, "Later quest status")
	await create_timer(0.4).timeout

	var cell := tree.get_item_area_rect(entry, 1).get_center()
	_hover(tree, cell)
	var initial := await _wait_for(tree, "Original status details")
	var panel := _panel(tree)
	var native := initial and panel != null and not panel.is_embedded() and not panel.has_focus()
	var original_id := panel.get_instance_id() if panel else 0
	var captured := await _shot(tree, "initial.png")
	var stationary := root.get_mouse_position()
	fixture.call("mutate", tree, entry, "other")
	await create_timer(0.2).timeout
	var unrelated := _panel(tree) != null and _panel(tree).get_instance_id() == original_id and _text(tree) == "Original status details"
	fixture.call("mutate", tree, entry, "cell")
	var updated := await _wait_for(tree, "Updated status details")
	var raw := entry.get_tooltip_text(1) == "Updated status details"
	var held := stationary == root.get_mouse_position()
	print("TREE_TOOLTIP initial=", initial, " native=", native, " captured=", captured, " unrelated=", unrelated,
		" raw_updated=", raw, " updated=", updated, " stationary=", held)
	var common := initial and native and captured and unrelated and raw and held
	if "--expect-stale" in OS.get_cmdline_user_args():
		var stale := _text(tree) == "Original status details"
		print("TREE_TOOLTIP_BASELINE stale=", stale)
		_finish(fixture, tree, common and not updated and stale)
		return
	if not common or not updated:
		_finish(fixture, tree, false)
		return

	var cell_capture := await _shot(tree, "updated.png")
	fixture.call("mutate", tree, entry, "fallback")
	var fallback := await _wait_for(tree, "Status")
	fixture.call("mutate", tree, entry, "rename")
	var rename := await _wait_for(tree, "Updated status")
	fixture.call("mutate", tree, entry, "disable")
	var hidden := await _wait_for(tree, "")
	fixture.call("mutate", tree, entry, "enable")
	await create_timer(0.2).timeout
	var stayed_hidden := _text(tree) == "" and stationary == root.get_mouse_position()
	print("TREE_TOOLTIP_CELL captured=", cell_capture, " fallback=", fallback, " rename=", rename,
		" hidden=", hidden, " stayed_hidden=", stayed_hidden)

	var button_point := _button_point(tree, entry)
	_move(OUTSIDE)
	await process_frame
	_hover(tree, button_point)
	var button := await _wait_for(tree, "Original row action")
	stationary = root.get_mouse_position()
	fixture.call("mutate", tree, entry, "button")
	var button_updated := await _wait_for(tree, "Updated row action")
	var button_capture := await _shot(tree, "button.png")
	var button_held := stationary == root.get_mouse_position()
	print("TREE_TOOLTIP_BUTTON hit=", button, " updated=", button_updated, " captured=", button_capture, " stationary=", button_held)

	_hover(tree, Vector2(cell.x, 9))
	var header := await _wait_for(tree, "Original column details")
	stationary = root.get_mouse_position()
	fixture.call("mutate", tree, entry, "header")
	var header_updated := await _wait_for(tree, "Updated column details")
	var header_capture := await _shot(tree, "header.png")
	fixture.call("mutate", tree, entry, "clear-header")
	var header_cleared := await _wait_for(tree, "")
	var header_held := stationary == root.get_mouse_position()
	print("TREE_TOOLTIP_HEADER hit=", header, " updated=", header_updated, " captured=", header_capture,
		" cleared=", header_cleared, " stationary=", header_held)

	_hover(tree, cell)
	var reopened := await _wait_for(tree, "Updated status")
	stationary = root.get_mouse_position()
	fixture.call("mutate", tree, parent, "collapse")
	var collapsed := await _wait_for(tree, "Next quest status")
	fixture.call("mutate", tree, parent, "expand")
	var expanded := await _wait_for(tree, "Updated status")
	var entry_id := entry.get_instance_id()
	fixture.call("mutate", tree, entry, "remove")
	var detached := entry.get_parent() == null and parent.get_child_count() == 0
	entry.free()
	var removed := await _wait_for(tree, "Next quest status") and detached and not is_instance_id_valid(entry_id)
	fixture.call("mutate", tree, parent, "clear")
	var cleared := await _wait_for(tree, "") and tree.get_root() == null
	var layout_held := stationary == root.get_mouse_position()
	print("TREE_TOOLTIP_LAYOUT reopened=", reopened, " collapsed=", collapsed, " expanded=", expanded,
		" removed=", removed, " cleared=", cleared, " stationary=", layout_held)
	var passed := common and cell_capture and fallback and rename and hidden and stayed_hidden
	passed = passed and button and button_updated and button_capture and button_held
	passed = passed and header and header_updated and header_capture and header_cleared and header_held
	passed = passed and reopened and collapsed and expanded and removed and cleared and layout_held
	_finish(fixture, tree, passed)


func _finish(fixture: Node, tree: Tree, passed: bool) -> void:
	var id := tree.get_instance_id()
	fixture.free()
	tree.free()
	var released := not is_instance_id_valid(id)
	print("TREE_TOOLTIP_RESULT passed=", passed, " released=", released)
	quit(0 if passed and released else 1)
