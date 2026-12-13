extends RefCounted

const SCRIPT := "res://scripts/kotlin_tab_menu_tooltip.kt"


func _shortcut(root: Window) -> void:
	for down in [true, false]:
		var event := InputEventKey.new()
		event.device = InputEvent.DEVICE_ID_KEYBOARD
		event.window_id = root.get_window_id()
		event.keycode = KEY_F6
		event.pressed = down
		Input.parse_input_event(event)
		Input.flush_buffered_events()
	await root.get_tree().process_frame


func _click(root: Window, point: Vector2) -> void:
	for down in [true, false]:
		var event := InputEventMouseButton.new()
		event.device = 512
		event.window_id = root.get_window_id()
		event.button_index = MOUSE_BUTTON_LEFT
		event.button_mask = MOUSE_BUTTON_MASK_LEFT if down else 0
		event.pressed = down
		event.position = root.get_final_transform() * point
		event.global_position = event.position
		Input.parse_input_event(event)
		Input.flush_buffered_events()
		await root.get_tree().process_frame


func run(root: Window) -> bool:
	var embedded := root.gui_embed_subwindows
	root.gui_embed_subwindows = true
	var fixture := Node.new()
	fixture.set_script(load(SCRIPT))
	root.add_child(fixture)
	var bar := MenuBar.new()
	bar.prefer_global_menu = false
	bar.position = Vector2(32, 28)
	bar.size = Vector2(360, 40)
	root.add_child(bar)
	var hits: Array[int] = []
	for index in 2:
		var popup := PopupMenu.new()
		popup.name = "Action%d" % index
		popup.prefer_native_menu = false
		popup.add_item("Equip" if index == 0 else "Invite", 10 + index, KEY_F6)
		popup.id_pressed.connect(func(id: int): hits.append(id))
		bar.add_child(popup)
		bar.set_menu_title(index, "Actions")
	var equip := bar.get_menu_popup(0)
	var invite := bar.get_menu_popup(1)
	bar.set_menu_disabled(0, true)
	await _shortcut(root)
	var baseline := hits == [11]
	fixture.call("mutateBar", bar, "reorder")
	await _shortcut(root)
	var reordered := hits == [11, 11] and bar.get_menu_popup(0) == invite
	var before_hide := hits.size()
	fixture.call("mutateBar", bar, "hide")
	await _shortcut(root)
	var suppressed := hits.size() == before_hide
	fixture.call("mutateBar", bar, "show")
	await root.get_tree().process_frame
	await _click(root, bar.position + Vector2(24, 12))
	for frame in 4:
		await RenderingServer.frame_post_draw
	var opened := invite.visible and invite.is_embedded() and not equip.visible
	var image := root.get_texture().get_image()
	var drawn := image != null and image.save_png("user://export_menu.png") == OK
	var before_click := hits.size()
	if opened:
		await root.get_tree().create_timer(0.35).timeout
		await _click(root, Vector2(invite.position) + Vector2(invite.size) / 2)
	await root.get_tree().create_timer(0.2).timeout
	var selected := hits.slice(before_click) == [11] and not invite.visible
	var before_free := hits.size()
	var ids := [fixture.get_instance_id(), bar.get_instance_id(), invite.get_instance_id(), equip.get_instance_id()]
	bar.free()
	fixture.free()
	root.gui_embed_subwindows = embedded
	await _shortcut(root)
	var released := ids.all(func(id): return not is_instance_id_valid(id)) and hits.size() == before_free
	print("EXPORT_MENU baseline=", baseline, " reordered=", reordered, " suppressed=", suppressed,
			" opened=", opened, " drawn=", drawn, " selected=", selected, " released=", released, " hits=", hits)
	return baseline and reordered and suppressed and opened and drawn and selected and released
