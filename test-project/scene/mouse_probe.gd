extends Node

# P5-110 — matrix 7.1: the exported .app launched the way a double-click launches it (LaunchServices `open`, in the
# background so no window of the user's is deactivated), with a real macOS window and Kotlin controls in it.
#
# Mouse events enter through `Input.parse_input_event` — the one entry the macOS display server feeds every OS mouse
# event into (DisplayServerMacOS → Input::parse_input_event), so viewport picking, `_gui_input`, `_has_point` and
# drag-and-drop then run exactly as for a hand on the trackpad. Posting real OS pointer events needs macOS's
# "post events" permission for the process driving the test, which this host has not granted
# (logs/development/p5-macos-input-permission.log); the harness records that and does not move the user's cursor.

const VIRTUALS := "res://scripts/control_virtuals.kt"

var failures := 0

func _ready() -> void:
	# P5-133 — the window ignores the real pointer (OS mouse events pass through it): a person moving the mouse over
	# it while the test runs must neither steer the drag (measured once: a Release run's drop was lost) nor be caught by
	# the test window. Events injected through Input are unaffected.
	DisplayServer.window_set_flag(DisplayServer.WINDOW_FLAG_MOUSE_PASSTHROUGH, true)
	for i in 5:
		await get_tree().process_frame
	var display := DisplayServer.get_name()
	var size := DisplayServer.window_get_size()
	print("MOUSE_WINDOW display=", display, " size=", size, " mode=", DisplayServer.window_get_mode(), " focused=", DisplayServer.window_is_focused())
	_check(display == "macOS" and size.x > 0 and size.y > 0, "the product is not in a real macOS window: %s %s" % [display, str(size)])
	var button := _control(Vector2(40, 40))
	var source := _control(Vector2(200, 40))
	var target := _control(Vector2(360, 40))
	for i in 3:
		await get_tree().process_frame
	await _click(_window_point(button, Vector2(20, 20)))
	var bstate := str(button.call("kotlin_state"))
	print("MOUSE_CLICK ", bstate)
	_check(bstate.contains(" clicks=1 "), "a click through the window's input path did not reach the Kotlin control: %s" % bstate)
	await _drag(_window_point(source, Vector2(20, 30)), _window_point(target, Vector2(50, 40)))
	var src := str(source.call("kotlin_drag_state"))
	var dst := str(target.call("kotlin_drag_state"))
	print("MOUSE_DRAG source=", src, " target=", dst)
	_check(src.begins_with("drag=1 ") and dst.contains("dropped=payload@20,30->"), "the drag did not go Kotlin source → Kotlin target: %s / %s" % [src, dst])
	if _passive_pointer():
		_check(dst.ends_with("dropped=payload@20,30->50,40"), "drop missed the injected local point: %s" % dst)
	await RenderingServer.frame_post_draw
	var frame := get_viewport().get_texture().get_image()
	var saved := frame.save_png("user://mouse_probe_frame.png") if frame != null else ERR_CANT_CREATE
	print("MOUSE_FRAME size=", frame.get_size() if frame != null else Vector2i.ZERO, " saved=", saved)
	_check(frame != null and frame.get_width() > 0 and saved == OK, "the product could not capture its own frame")
	for c in [button, source, target]:
		c.free()
	print("MOUSE_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "mouse_probe", failures)

func _control(at: Vector2) -> Control:
	var control := Control.new()
	control.set_script(load(VIRTUALS))
	control.position = at
	control.size = Vector2(100, 100)
	control.mouse_filter = Control.MOUSE_FILTER_STOP
	var panel := ColorRect.new()
	panel.color = Color(0.2, 0.5, 0.9)
	panel.size = Vector2(100, 100)
	panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	control.add_child(panel)
	add_child(control)
	return control

## A point in window pixels, which is what the display server hands `Input`: the root's stretch transform applied.
func _window_point(control: Control, local: Vector2) -> Vector2:
	return get_tree().root.get_final_transform() * (control.get_global_transform() * local)

func _passive_pointer() -> bool:
	return OS.get_environment("GODOT_KOTLIN_PASSIVE_WINDOW") == "1" \
		and OS.get_environment("GODOT_KOTLIN_PASSIVE_POINTER") == "1"

func _send(event: InputEventMouse) -> void:
	# _perform_drop reads get_local_mouse_position(). The background display driver only
	# tracks explicit device 512 events addressed to this window.
	if _passive_pointer():
		event.device = 512
		event.window_id = get_window().get_window_id()
	Input.parse_input_event(event)
	Input.flush_buffered_events()
	await get_tree().process_frame
	await get_tree().process_frame

func _mouse_button(at: Vector2, pressed: bool) -> InputEventMouseButton:
	var e := InputEventMouseButton.new()
	e.button_index = MOUSE_BUTTON_LEFT
	e.button_mask = MOUSE_BUTTON_MASK_LEFT if pressed else 0
	e.pressed = pressed
	e.position = at
	e.global_position = at
	return e

func _motion(at: Vector2, relative: Vector2, held: bool) -> InputEventMouseMotion:
	var e := InputEventMouseMotion.new()
	e.position = at
	e.global_position = at
	e.relative = relative
	e.button_mask = MOUSE_BUTTON_MASK_LEFT if held else 0
	return e

func _click(at: Vector2) -> void:
	await _send(_motion(at, Vector2.ZERO, false))
	await _send(_mouse_button(at, true))
	await _send(_mouse_button(at, false))

func _drag(from: Vector2, to: Vector2) -> void:
	await _send(_motion(from, Vector2.ZERO, false))
	await _send(_mouse_button(from, true))
	var last := from
	for point in [from + Vector2(24, 0), to - Vector2(10, 0), to]:
		await _send(_motion(point, point - last, true))
		last = point
	await _send(_mouse_button(to, false))

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("MOUSE_FAIL ", detail)
