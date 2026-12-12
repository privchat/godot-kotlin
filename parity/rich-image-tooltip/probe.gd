extends SceneTree

const FIXTURE := "res://scripts/kotlin_rich_image_tooltip.kt"
const AT := Vector2(16, 12)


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


func _panel(parent: Node) -> PopupPanel:
	for child in parent.get_children(true):
		if child is PopupPanel and child.visible and not child.is_queued_for_deletion():
			return child
		var nested := _panel(child)
		if nested:
			return nested
	return null


func _text() -> String:
	var panel := _panel(root)
	var label := panel.get_child(0) as Label if panel and panel.get_child_count() else null
	return label.text if label else ""


func _wait_for(expected: String) -> bool:
	var deadline := Time.get_ticks_msec() + 1750
	while Time.get_ticks_msec() < deadline:
		if _text() == expected:
			return true
		await process_frame
	return false


func _capture(file: String) -> bool:
	await create_timer(0.15).timeout
	var panel := _panel(root)
	var image := panel.get_texture().get_image() if panel and panel.get_texture() else null
	return image != null and not image.is_empty() and image.save_png(OS.get_environment("RICH_IMAGE_TOOLTIP_LOGS").path_join(file)) == OK


func _check_public_tip(fixture: Node, label: RichTextLabel) -> void:
	var initial := label.get_tooltip(AT) == "Equipment original"
	fixture.call("change_tip", label, "party", "Party updated")
	fixture.call("change_tip", label, "missing", "Unreachable")
	var isolated := label.get_tooltip(AT) == "Equipment original"
	fixture.call("change_tip", label, "gear", "Equipment updated")
	var updated := label.get_tooltip(AT) == "Equipment updated"
	fixture.call("change_tip", label, "gear", "")
	var fallback := label.get_tooltip(AT) == "Mission log fallback"
	fixture.call("clear_log", label)
	await create_timer(0.25).timeout
	var cleared := label.get_tooltip(AT) == "Mission log fallback"
	var id := label.get_instance_id()
	label.free()
	fixture.free()
	var released := not is_instance_id_valid(id)
	print("RICH_IMAGE_REFERENCE initial=", initial, " isolated=", isolated, " updated=", updated,
		" fallback=", fallback, " cleared=", cleared, " released=", released)
	quit(0 if initial and isolated and updated and fallback and cleared and released else 1)


func _run() -> void:
	root.gui_embed_subwindows = false
	var script := load(FIXTURE) as Script
	var fixture := script.new() as Node if script and script.can_instantiate() else null
	if not fixture:
		quit(1)
		return
	root.add_child(fixture)
	var label := RichTextLabel.new()
	label.threaded = true
	label.tooltip_text = "Mission log fallback"
	label.position = Vector2(20, 20)
	label.size = Vector2(320, 90)
	root.add_child(label)
	var image := Image.create_empty(32, 24, false, Image.FORMAT_RGBA8)
	image.fill(Color.YELLOW)
	var icon := ImageTexture.create_from_image(image)
	fixture.call("add_icon", label, icon, "gear", "Equipment original")
	label.newline()
	fixture.call("add_icon", label, icon, "party", "Party original")
	for i in range(12):
		label.newline()
		label.add_text("Mission entry " + str(i))
	await create_timer(0.4).timeout
	if DisplayServer.get_name() == "headless":
		await _check_public_tip(fixture, label)
		return
	_move(label.position + AT)
	var initial := await _wait_for("Equipment original")
	var panel := _panel(root)
	var native := panel != null and not panel.is_embedded() and not panel.has_focus()
	var panel_id := panel.get_instance_id() if panel else 0
	var captured := await _capture("initial.png")
	var pointer := root.get_mouse_position()
	fixture.call("change_tip", label, "party", "Party updated")
	fixture.call("change_tip", label, "missing", "Unreachable")
	await create_timer(0.15).timeout
	panel = _panel(root)
	var untouched := panel != null and panel.get_instance_id() == panel_id and _text() == "Equipment original"
	fixture.call("change_tip", label, "gear", "Equipment updated")
	var updated := await _wait_for("Equipment updated")
	var raw := label.get_tooltip(AT) == "Equipment updated"
	var stationary := root.get_mouse_position() == pointer
	print("RICH_IMAGE_TOOLTIP initial=", initial, " native=", native, " captured=", captured,
		" unrelated=", untouched, " raw=", raw, " updated=", updated, " stationary=", stationary)

	var common := initial and native and captured and untouched and raw and stationary
	var before := "--expect-stale" in OS.get_cmdline_user_args()
	var passed := before and common and not updated and _text() == "Equipment original"
	if not before and common and updated:
		var new_capture := await _capture("updated.png")
		fixture.call("change_tip", label, "gear", "")
		var fallback := await _wait_for("Mission log fallback")
		var fallback_capture := await _capture("fallback.png")
		fixture.call("change_tip", label, "gear", "Equipment restored")
		var restored := await _wait_for("Equipment restored")
		var scroll := label.get_v_scroll_bar()
		# Scroll just enough that the second inline icon is at the same window position.
		for y in range(int(AT.y) + 1, int(label.size.y)):
			if label.get_tooltip(Vector2(AT.x, y)) == "Party updated":
				scroll.value = y - AT.y + 4
				break
		var scroll_correct := label.get_tooltip(AT) == "Party updated"
		var scrolled := await _wait_for("Party updated")
		var scroll_capture := await _capture("scrolled.png")
		fixture.call("clear_log", label)
		label.is_finished()
		var cleared := await _wait_for("Mission log fallback")
		var pointer_held := pointer == root.get_mouse_position()
		print("RICH_IMAGE_TOOLTIP_LAYOUT updated_capture=", new_capture, " fallback=", fallback,
			" fallback_capture=", fallback_capture, " restored=", restored, " scroll_hit=", scroll_correct,
			" scrolled=", scrolled, " scroll_capture=", scroll_capture, " cleared=", cleared, " stationary=", pointer_held)
		passed = new_capture and fallback and fallback_capture and restored and scroll_correct and scrolled and scroll_capture and cleared and pointer_held

	var label_id := label.get_instance_id()
	var fixture_id := fixture.get_instance_id()
	label.free()
	fixture.free()
	await process_frame
	var released := not is_instance_id_valid(label_id) and not is_instance_id_valid(fixture_id) and _panel(root) == null
	print("RICH_IMAGE_TOOLTIP_RESULT passed=", passed, " released=", released)
	quit(0 if passed and released else 1)
