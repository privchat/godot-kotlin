extends SceneTree

const FIXTURE := "res://scripts/kotlin_item_list_tooltip.kt"
const OUTSIDE := Vector2(400, 225)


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


func _panel(list: ItemList) -> PopupPanel:
	for child in list.get_children():
		if child is PopupPanel and child.visible and not child.is_queued_for_deletion():
			return child
	return null


func _text(list: ItemList) -> String:
	var panel := _panel(list)
	var label := panel.get_child(0) as Label if panel and panel.get_child_count() else null
	return label.text if label else ""


func _wait_for(list: ItemList, expected: String) -> bool:
	var deadline := Time.get_ticks_msec() + 1200
	while Time.get_ticks_msec() < deadline:
		if _text(list) == expected:
			return true
		await process_frame
	return false


func _shot(list: ItemList, file: String) -> bool:
	await create_timer(0.15).timeout
	var panel := _panel(list)
	if not panel or not panel.get_texture():
		return false
	var image := panel.get_texture().get_image()
	return image != null and not image.is_empty() and image.save_png(OS.get_environment("ITEM_TOOLTIP_LOGS").path_join(file)) == OK


func _run() -> void:
	root.gui_embed_subwindows = false
	var script := load(FIXTURE) as Script
	var fixture := script.new() as Node if script and script.can_instantiate() else null
	if fixture == null:
		quit(1)
		return
	root.add_child(fixture)
	var list := ItemList.new()
	list.position = Vector2(20, 20)
	list.size = Vector2(260, 130)
	list.max_columns = 1
	root.add_child(list)
	for caption in ["First item", "Second item", "Third item", "Fourth item", "Fifth item", "Sixth item", "Seventh item", "Eighth item"]:
		list.add_item(caption)
	list.set_item_tooltip(0, "Original item details")
	await create_timer(0.4).timeout
	var at := list.get_global_transform_with_canvas() * list.get_item_rect(0).get_center()
	_move(at)
	var initial := await _wait_for(list, "Original item details")
	var original_panel := _panel(list)
	var native := initial and original_panel != null and not original_panel.is_embedded() and not original_panel.has_focus()
	var original_id := original_panel.get_instance_id() if original_panel else 0
	var captured := await _shot(list, "initial.png")
	var stationary := root.get_mouse_position()

	fixture.call("mutate", list, "other")
	await create_timer(0.2).timeout
	var unrelated := _panel(list) != null and _panel(list).get_instance_id() == original_id and _text(list) == "Original item details"
	fixture.call("mutate", list, "update")
	var updated := await _wait_for(list, "Updated item details")
	var raw_updated := list.get_item_tooltip(0) == "Updated item details"
	var unchanged_pointer := root.get_mouse_position() == stationary
	var common := initial and native and captured and unrelated and raw_updated and unchanged_pointer
	print("ITEM_TOOLTIP initial=", initial, " native=", native, " captured=", captured, " unrelated=", unrelated,
		" raw_updated=", raw_updated, " updated=", updated, " stationary=", unchanged_pointer)
	if "--expect-stale" in OS.get_cmdline_user_args():
		var old_still_visible := _text(list) == "Original item details"
		print("ITEM_TOOLTIP_BASELINE stale=", old_still_visible)
		_finish(fixture, list, common and not updated and old_still_visible)
		return
	if not common or not updated:
		_finish(fixture, list, false)
		return

	var updated_capture := await _shot(list, "updated.png")
	fixture.call("mutate", list, "fallback")
	var fallback := await _wait_for(list, "First item")
	fixture.call("mutate", list, "rename")
	var renamed := await _wait_for(list, "Renamed token")
	fixture.call("mutate", list, "move")
	var moved := await _wait_for(list, "Updated other details")
	fixture.call("mutate", list, "remove")
	var removed := await _wait_for(list, "Renamed token")
	fixture.call("mutate", list, "disable")
	var hidden := await _wait_for(list, "")
	var mutation_stationary := stationary == root.get_mouse_position()
	fixture.call("mutate", list, "enable")
	await create_timer(0.2).timeout
	var enable_stayed_hidden := _text(list) == ""
	print("ITEM_TOOLTIP_MUTATIONS fallback=", fallback, " renamed=", renamed, " moved=", moved,
		" removed=", removed, " hidden=", hidden, " enable_stayed_hidden=", enable_stayed_hidden,
		" stationary=", mutation_stationary, " captured=", updated_capture)

	_move(OUTSIDE)
	await process_frame
	_move(at)
	var reopened := await _wait_for(list, "Renamed token")
	stationary = root.get_mouse_position()
	list.get_v_scroll_bar().value = list.get_item_rect(1).position.y - list.get_item_rect(0).position.y
	var scrolled := await _wait_for(list, "Third item")
	var scrolled_capture := await _shot(list, "scrolled.png")
	fixture.call("mutate", list, "clear")
	var cleared := await _wait_for(list, "")
	var scroll_stationary := stationary == root.get_mouse_position()
	print("ITEM_TOOLTIP_REFLOW reopened=", reopened, " scrolled=", scrolled, " captured=", scrolled_capture,
		" cleared=", cleared, " stationary=", scroll_stationary)
	var passed := common and updated_capture and fallback and renamed and moved and removed and hidden
	passed = passed and mutation_stationary and enable_stayed_hidden and reopened and scrolled and scrolled_capture and cleared and scroll_stationary
	_finish(fixture, list, passed)


func _finish(fixture: Node, list: ItemList, passed: bool) -> void:
	var id := list.get_instance_id()
	fixture.free()
	list.free()
	var released := not is_instance_id_valid(id)
	print("ITEM_TOOLTIP_RESULT passed=", passed, " released=", released)
	quit(0 if passed and released else 1)
