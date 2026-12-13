extends SceneTree

const FIXTURE := "res://scripts/kotlin_keyboard_focus_routes.kt"
const ROUTE := NodePath("../Last")


func _initialize() -> void:
	_run.call_deferred()


func _button(fixture: Node, menu: Control, id: String, left: int) -> Button:
	var button := Button.new()
	button.name = id
	button.text = id
	button.position = Vector2(left, 65)
	button.size = Vector2(78, 38)
	menu.add_child(button)
	fixture.call("watch_focus", button)
	return button


func _check_key(fixture: Node, from: Button, target: Button, key: Key, reverse := false) -> bool:
	from.grab_focus()
	var before := int(fixture.call("focus_count"))
	for down in [true, false]:
		var event := InputEventKey.new()
		event.device = InputEvent.DEVICE_ID_KEYBOARD
		event.window_id = root.get_window_id()
		event.keycode = key
		event.shift_pressed = reverse
		event.pressed = down
		Input.parse_input_event(event)
		Input.flush_buffered_events()
	var owner := root.gui_get_focus_owner()
	var expected_entries := 0 if target == from else 1
	var observed_entries := int(fixture.call("focus_count")) - before
	if owner != target or observed_entries != expected_entries:
		print("FOCUS MISMATCH from=", from.name, " expected=", target.name, " owner=", owner, " enters=", observed_entries)
	return owner == target and observed_entries == expected_entries


func _capture(file: String) -> bool:
	for frame in range(4):
		await RenderingServer.frame_post_draw
		await process_frame
	var image := root.get_texture().get_image()
	return image != null and not image.is_empty() and image.save_png(
		OS.get_environment("KEYBOARD_FOCUS_LOGS").path_join(file)) == OK


func _run() -> void:
	var script := load(FIXTURE) as Script
	var fixture := script.new() as Node if script and script.can_instantiate() else null
	if not fixture:
		quit(1)
		return
	root.add_child(fixture)
	var menu := Control.new()
	menu.size = Vector2(460, 240)
	root.add_child(menu)
	var first := _button(fixture, menu, "First", 15)
	var middle := _button(fixture, menu, "Middle", 115)
	var last := _button(fixture, menu, "Last", 215)
	await process_frame
	var default_keys := _check_key(fixture, first, middle, KEY_TAB)
	default_keys = _check_key(fixture, middle, first, KEY_TAB, true) and default_keys
	var configured := bool(fixture.call("configure_route", first, ROUTE))
	configured = bool(fixture.call("configure_route", middle, ROUTE)) and configured
	var authored := _check_key(fixture, first, last, KEY_TAB)
	authored = _check_key(fixture, middle, last, KEY_TAB, true) and authored
	authored = _check_key(fixture, first, last, KEY_RIGHT) and authored
	var valid_frame := await _capture("valid.png")

	last.set_focus_neighbor(SIDE_RIGHT, NodePath("../Middle"))
	last.hide()
	var skipped := _check_key(fixture, first, middle, KEY_TAB)
	skipped = _check_key(fixture, middle, first, KEY_TAB, true) and skipped
	skipped = _check_key(fixture, first, middle, KEY_RIGHT) and skipped
	last.free()

	var before := "--expect-stale" in OS.get_cmdline_user_args()
	var missing := _check_key(fixture, first, first if before else middle, KEY_TAB)
	missing = _check_key(fixture, middle, middle if before else first, KEY_TAB, true) and missing
	missing = _check_key(fixture, first, first if before else middle, KEY_RIGHT) and missing
	var missing_frame := await _capture("removed.png")

	var wrong_type := Node.new()
	wrong_type.name = "Last"
	menu.add_child(wrong_type)
	var wrong := _check_key(fixture, first, first if before else middle, KEY_TAB)
	wrong = _check_key(fixture, middle, middle if before else first, KEY_TAB, true) and wrong
	wrong = _check_key(fixture, first, first if before else middle, KEY_RIGHT) and wrong
	wrong_type.free()

	var preserved := first.focus_next == ROUTE and middle.focus_previous == ROUTE \
		and first.get_focus_neighbor(SIDE_RIGHT) == ROUTE
	last = _button(fixture, menu, "Last", 215)
	var restored := _check_key(fixture, first, last, KEY_TAB)
	restored = _check_key(fixture, middle, last, KEY_TAB, true) and restored
	restored = _check_key(fixture, first, last, KEY_RIGHT) and restored
	print("KEYBOARD_FOCUS default=", default_keys, " configured=", configured,
		" authored=", authored, " hidden=", skipped)
	print("KEYBOARD_FOCUS_CASES missing=", "stuck" if before and missing else missing,
		" wrong_type=", "stuck" if before and wrong else wrong,
		" paths_preserved=", preserved, " restored=", restored)
	var id := fixture.get_instance_id()
	menu.free()
	fixture.free()
	await process_frame
	var released := not is_instance_id_valid(id) and root.gui_get_focus_owner() == null
	var passed := default_keys and configured and authored and skipped and valid_frame and missing_frame \
		and missing and wrong and preserved and restored
	print("KEYBOARD_FOCUS_RESULT passed=", passed, " released=", released)
	quit(0 if passed and released else 1)
