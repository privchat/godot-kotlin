extends SceneTree

const FIXTURE := "res://scripts/kotlin_tab_menu_tooltip.kt"


func _initialize() -> void:
	_run.call_deferred()


func _move(window: Window, point: Vector2) -> void:
	var event := InputEventMouseMotion.new()
	event.device = 512
	event.window_id = window.get_window_id()
	event.position = window.get_final_transform() * point
	event.global_position = event.position
	event.relative = Vector2(4, 4)
	Input.parse_input_event(event)
	Input.flush_buffered_events()


func _panel(parent: Node) -> PopupPanel:
	for child in parent.get_children(true):
		if child is PopupPanel:
			if child.visible and not child.is_queued_for_deletion():
				return child
		else:
			var nested := _panel(child)
			if nested:
				return nested
	return null


func _text(target: Node) -> String:
	var panel := _panel(target)
	var label := panel.get_child(0) as Label if panel and panel.get_child_count() else null
	return label.text if label else ""


func _wait_for(target: Node, expected: String) -> bool:
	var deadline := Time.get_ticks_msec() + 1250
	while Time.get_ticks_msec() < deadline:
		if _text(target) == expected:
			return true
		await process_frame
	return false


func _capture(target: Node, file: String) -> bool:
	await create_timer(0.15).timeout
	var panel := _panel(target)
	if not panel or not panel.get_texture():
		return false
	var image := panel.get_texture().get_image()
	return image != null and not image.is_empty() and image.save_png(OS.get_environment("MENU_BAR_TOOLTIP_LOGS").path_join(file)) == OK


func _native(panel: PopupPanel) -> bool:
	return panel != null and not panel.is_embedded() and not panel.has_focus()


func _bar() -> MenuBar:
	var bar := MenuBar.new()
	bar.prefer_global_menu = false
	bar.position = Vector2(20, 20)
	bar.size = Vector2(420, 42)
	root.add_child(bar)
	for title in ["Inventory", "Party", "Map"]:
		var popup := PopupMenu.new()
		popup.name = title
		popup.prefer_native_menu = false
		bar.add_child(popup)
		var idx := bar.get_menu_count() - 1
		bar.set_menu_title(idx, "Inventory and party")
		bar.set_menu_tooltip(idx, title + " original")
	return bar


func _identity(fixture: Node, original: bool) -> bool:
	var bar := _bar()
	var party := bar.get_menu_popup(1)
	var gear := bar.get_menu_popup(0)
	var spacer := Node.new()
	bar.add_child(spacer)
	bar.move_child(spacer, 1)
	bar.set_menu_hidden(1, true)
	bar.set_menu_disabled(0, true)
	fixture.call("mutateBar", bar, "reorder")
	var order := bar.get_menu_popup(0) == party and bar.get_menu_popup(1) == gear
	var follows := bar.get_menu_tooltip(0) == "Party original" and bar.get_menu_tooltip(1) == "Inventory original"
	var flags := bar.is_menu_hidden(0) and not bar.is_menu_hidden(1) and bar.is_menu_disabled(1) and not bar.is_menu_disabled(0)
	var stale := bar.get_menu_tooltip(0) == "Inventory original" and bar.get_menu_tooltip(1) == "Party original" and bar.is_menu_hidden(1) and bar.is_menu_disabled(0)
	# Move the popup forwards as well, crossing an unrelated child.
	bar.move_child(party, bar.get_child_count() - 1)
	var forward := bar.get_menu_popup(2) == party and bar.get_menu_tooltip(2) == "Party original" and bar.is_menu_hidden(2) and bar.is_menu_disabled(0)
	print("MENU_BAR_TOOLTIP_ID order=", order, " follows=", follows, " flags=", flags, " stale=", stale, " forward=", forward)
	var id := party.get_instance_id()
	bar.free()
	return order and not is_instance_id_valid(id) and (stale if original else follows and flags and forward)


func _hover(fixture: Node, original: bool, rtl: bool) -> bool:
	var bar := _bar()
	bar.layout_direction = Control.LAYOUT_DIRECTION_RTL if rtl else Control.LAYOUT_DIRECTION_LTR
	await create_timer(0.25).timeout
	var at := Vector2(bar.size.x - 65 if rtl else 65, 12)
	_move(root, bar.get_global_transform_with_canvas() * at)
	var initial := await _wait_for(bar, "Inventory original")
	var panel := _panel(bar)
	var native := _native(panel)
	var id := panel.get_instance_id() if panel else 0
	var captured := rtl or await _capture(bar, "initial.png")
	var mouse := root.get_mouse_position()
	fixture.call("mutateBar", bar, "other")
	await create_timer(0.16).timeout
	var kept := _panel(bar) != null and _panel(bar).get_instance_id() == id
	fixture.call("mutateBar", bar, "update")
	var raw := bar.get_menu_tooltip(0) == "Inventory updated"
	var updated := await _wait_for(bar, "Inventory updated")
	var stale := not updated and _text(bar) == "Inventory original"
	print("MENU_BAR_TOOLTIP rtl=", rtl, " initial=", initial, " native=", native, " captured=", captured, " kept=", kept, " raw=", raw, " updated=", updated, " stale=", stale)
	var passed := initial and native and captured and kept and raw and mouse == root.get_mouse_position()
	if original:
		passed = passed and stale
	else:
		var frame := rtl or await _capture(bar, "updated.png")
		fixture.call("mutateBar", bar, "hide")
		var hidden := await _wait_for(bar, "Party updated")
		fixture.call("mutateBar", bar, "show")
		var shown := await _wait_for(bar, "Inventory updated")
		fixture.call("mutateBar", bar, "reorder")
		var reordered := await _wait_for(bar, "Party updated")
		var second := rtl or await _capture(bar, "party.png")
		fixture.call("mutateBar", bar, "rename")
		var moved := await _wait_for(bar, "Inventory updated")
		fixture.call("mutateBar", bar, "expand")
		var expanded := await _wait_for(bar, "Party updated")
		var removed_id := bar.get_menu_popup(0).get_instance_id()
		bar.get_menu_popup(0).free()
		var removed := await _wait_for(bar, "Inventory updated") and not is_instance_id_valid(removed_id)
		fixture.call("mutateBar", bar, "clear")
		var cleared := await _wait_for(bar, "") and _panel(bar) == null
		var held := mouse == root.get_mouse_position()
		_move(root, Vector2(12, 360))
		await process_frame
		fixture.call("mutateBar", bar, "restore")
		# Re-enter at the exact same viewport position. RTL layout can move
		# the local origin when the number of menus changes.
		var local := bar.get_global_transform_with_canvas().affine_inverse() * mouse
		print("REENTRY rtl=", rtl, " before=", at, " now=", local, " hit=", bar.get_tooltip(local), " old_hit=", bar.get_tooltip(at))
		_move(root, mouse)
		var restored := await _wait_for(bar, "Party restored") and _native(_panel(bar))
		var restored_id := _panel(bar).get_instance_id() if restored else 0
		_move(root, Vector2(12, 360))
		await create_timer(0.2).timeout
		var exited := restored and _panel(bar) == null and not is_instance_id_valid(restored_id)
		print("MENU_BAR_TOOLTIP_MUTATE rtl=", rtl, " frame=", frame and second, " hidden=", hidden, " shown=", shown, " reordered=", reordered, " moved=", moved, " expanded=", expanded, " removed=", removed, " cleared=", cleared, " held=", held, " restored=", restored, " exited=", exited)
		passed = passed and updated and frame and hidden and shown and reordered and second and moved and expanded and removed and cleared and held and restored and exited
	var bar_id := bar.get_instance_id()
	bar.free()
	await process_frame
	return passed and not is_instance_id_valid(bar_id) and not is_instance_id_valid(id)


func _run() -> void:
	root.gui_embed_subwindows = false
	var script := load(FIXTURE) as Script
	var fixture := script.new() as Node if script and script.can_instantiate() else null
	if not fixture:
		quit(1)
		return
	root.add_child(fixture)
	var original := "--expect-stale" in OS.get_cmdline_user_args()
	var passed := _identity(fixture, original)
	if DisplayServer.get_name() != "headless":
		for rtl in [false, true]:
			passed = await _hover(fixture, original, rtl) and passed
	var id := fixture.get_instance_id()
	fixture.free()
	var released := not is_instance_id_valid(id)
	print("MENU_BAR_TOOLTIP_RESULT passed=", passed, " released=", released)
	quit(0 if passed and released else 1)
