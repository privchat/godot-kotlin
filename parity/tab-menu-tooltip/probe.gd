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
	return image != null and not image.is_empty() and image.save_png(OS.get_environment("TAB_MENU_TOOLTIP_LOGS").path_join(file)) == OK


func _native(panel: PopupPanel) -> bool:
	return panel != null and not panel.is_embedded() and not panel.has_focus()


func _tabs(fixture: Node, expect_stale: bool) -> bool:
	var tabs := TabContainer.new()
	tabs.position = Vector2(20, 20)
	tabs.size = Vector2(390, 100)
	root.add_child(tabs)
	for title in ["Gear", "Lore", "Map"]:
		var page := Control.new()
		page.name = title
		tabs.add_child(page)
	for index in range(3):
		tabs.set_tab_tooltip(index, ["Inventory original", "Party original", "Map original"][index])
	var bar := tabs.get_tab_bar()
	await create_timer(0.3).timeout
	var at := bar.get_global_transform_with_canvas() * bar.get_tab_rect(0).get_center()
	_move(root, at)
	var initial := await _wait_for(bar, "Inventory original")
	var panel := _panel(bar)
	var native := _native(panel)
	var id := panel.get_instance_id() if panel else 0
	var captured := await _capture(bar, "tab-initial.png")
	var mouse := root.get_mouse_position()
	fixture.call("mutateTabs", tabs, "other")
	await create_timer(0.15).timeout
	var preserved := _panel(bar) != null and _panel(bar).get_instance_id() == id
	fixture.call("mutateTabs", tabs, "update")
	var updated := await _wait_for(bar, "Inventory updated")
	var same_pointer := mouse == root.get_mouse_position()
	var raw := tabs.get_tab_tooltip(0) == "Inventory updated"
	var stale := not updated and _text(bar) == "Inventory original"
	print("TAB_MENU_TOOLTIP tabs initial=", initial, " native=", native, " captured=", captured,
		" preserved=", preserved, " raw=", raw, " updated=", updated, " stale=", stale, " stationary=", same_pointer)
	var common := initial and native and captured and preserved and raw and same_pointer
	var passed := expect_stale and common and stale
	if not expect_stale and common and updated:
		var update_capture := await _capture(bar, "tab-updated.png")
		fixture.call("mutateTabs", tabs, "hide")
		var hidden := await _wait_for(bar, "Party updated")
		fixture.call("mutateTabs", tabs, "show")
		var shown := await _wait_for(bar, "Inventory updated")
		fixture.call("mutateTabs", tabs, "reorder")
		var reordered := await _wait_for(bar, "Party updated")
		var order := tabs.get_tab_control(2).name == &"Gear"
		fixture.call("mutateTabs", tabs, "clear")
		var cleared := await _wait_for(bar, "")
		var held := mouse == root.get_mouse_position()
		print("TAB_MENU_TOOLTIP_TABS captured=", update_capture, " hidden=", hidden, " shown=", shown,
			" reordered=", reordered, " order=", order, " cleared=", cleared, " stationary=", held)
		passed = update_capture and hidden and shown and reordered and order and cleared and held
	var tabs_id := tabs.get_instance_id()
	tabs.free()
	return passed and not is_instance_id_valid(tabs_id)


func _menu(fixture: Node, expect_stale: bool) -> bool:
	var menu := PopupMenu.new()
	menu.prefer_native_menu = false
	menu.gui_embed_subwindows = false
	root.add_child(menu)
	menu.add_item("Equip", 10)
	menu.add_item("Inspect", 20)
	menu.set_item_tooltip(0, "Equip original")
	menu.set_item_tooltip(1, "Inspect original")
	menu.popup(Rect2i(root.position + Vector2i(20, 20), Vector2i(290, 120)))
	await create_timer(0.35).timeout
	_move(menu, Vector2(30, 18))
	var initial := await _wait_for(menu, "Equip original")
	var real := _native(_panel(menu)) and not menu.is_embedded()
	var panel := _panel(menu)
	var id := panel.get_instance_id() if panel else 0
	var captured := await _capture(menu, "menu-initial.png")
	var mouse := menu.get_mouse_position()
	fixture.call("mutateMenu", menu, "other")
	await create_timer(0.15).timeout
	var preserved := _panel(menu) != null and _panel(menu).get_instance_id() == id
	fixture.call("mutateMenu", menu, "update")
	var updated := await _wait_for(menu, "Equip updated")
	var same_pointer := mouse == menu.get_mouse_position()
	var raw := menu.get_item_tooltip(0) == "Equip updated"
	var stale := not updated and _text(menu) == "Equip original"
	print("TAB_MENU_TOOLTIP menu initial=", initial, " native=", real, " captured=", captured,
		" preserved=", preserved, " raw=", raw, " updated=", updated, " stale=", stale, " stationary=", same_pointer)
	var common := initial and real and captured and preserved and raw and same_pointer
	var passed := expect_stale and common and stale
	if not expect_stale and common and updated:
		var update_capture := await _capture(menu, "menu-updated.png")
		fixture.call("mutateMenu", menu, "remove")
		var removed := await _wait_for(menu, "Inspect updated") and menu.get_item_id(0) == 20
		fixture.call("mutateMenu", menu, "clear")
		var cleared := await _wait_for(menu, "")
		fixture.call("mutateMenu", menu, "restore")
		var held := mouse == menu.get_mouse_position()
		_move(menu, Vector2(5, 68))
		await process_frame
		_move(menu, Vector2(30, 18))
		var shown := await _wait_for(menu, "Inspect restored")
		fixture.call("mutateMenu", menu, "hide")
		var hidden := await _wait_for(menu, "") and not menu.visible
		print("TAB_MENU_TOOLTIP_MENU captured=", update_capture, " removed=", removed, " cleared=", cleared,
			" stationary=", held, " reopened=", shown, " hidden=", hidden)
		passed = update_capture and removed and cleared and held and shown and hidden
	var menu_id := menu.get_instance_id()
	menu.free()
	return passed and not is_instance_id_valid(menu_id)


func _run() -> void:
	root.gui_embed_subwindows = false
	var script := load(FIXTURE) as Script
	var fixture := script.new() as Node if script and script.can_instantiate() else null
	if not fixture:
		quit(1)
		return
	root.add_child(fixture)
	var expect_stale := "--expect-stale" in OS.get_cmdline_user_args()
	var tabs := await _tabs(fixture, expect_stale)
	var menu := await _menu(fixture, expect_stale)
	var id := fixture.get_instance_id()
	fixture.free()
	var released := not is_instance_id_valid(id) and tabs and menu
	print("TAB_MENU_TOOLTIP_RESULT passed=", tabs and menu, " released=", released)
	quit(0 if released else 1)
