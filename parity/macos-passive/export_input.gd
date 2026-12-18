extends RefCounted

# Only staged into the acceptance copy. All Kotlin scripts must resolve from the native library.
const FOCUS := "res://scripts/kotlin_keyboard_focus_routes.kt"
const TOUCH := "res://scripts/kotlin_touch_surface.kt"


func _key(root: Window, watcher: Node, start: Button, target: Button, code: Key) -> bool:
	start.grab_focus()
	var calls := int(watcher.call("focus_count"))
	for down in [true, false]:
		var event := InputEventKey.new()
		event.device = InputEvent.DEVICE_ID_KEYBOARD
		event.window_id = root.get_window_id()
		event.keycode = code
		event.pressed = down
		Input.parse_input_event(event)
		Input.flush_buffered_events()
	return root.gui_get_focus_owner() == target and int(watcher.call("focus_count")) == calls + 1


func _keyboard(root: Window) -> bool:
	var watcher := Node.new()
	watcher.set_script(load(FOCUS))
	root.add_child(watcher)
	var menu := Control.new()
	menu.size = Vector2(450, 150)
	root.add_child(menu)
	var buttons: Array[Button] = []
	for id in ["Start", "Middle", "Other"]:
		var button := Button.new()
		button.name = id
		button.text = id
		button.position = Vector2(110 * buttons.size(), 20)
		button.size = Vector2(96, 44)
		menu.add_child(button)
		buttons.append(button)
		watcher.call("watch_focus", button)
	await root.get_tree().process_frame
	var ok := bool(watcher.call("configure_route", buttons[0], NodePath("../Other")))
	ok = _key(root, watcher, buttons[0], buttons[2], KEY_TAB) and ok
	buttons[2].free()
	ok = _key(root, watcher, buttons[0], buttons[1], KEY_TAB) and ok
	ok = _key(root, watcher, buttons[0], buttons[1], KEY_RIGHT) and ok
	menu.free()
	watcher.free()
	return ok and root.gui_get_focus_owner() == null


func _send(root: Window, finger: int, point: Vector2, phase: String, delta := Vector2.ZERO) -> void:
	var event: InputEventFromWindow
	if phase == "drag":
		var drag := InputEventScreenDrag.new()
		drag.index = finger
		drag.position = point
		drag.relative = delta
		drag.screen_relative = delta
		event = drag
	else:
		var touch := InputEventScreenTouch.new()
		touch.index = finger
		touch.position = point
		touch.pressed = phase == "down"
		touch.canceled = phase == "cancel"
		event = touch
	event.window_id = root.get_window_id()
	root.push_input(event, true)


func _tile(view: SubViewport, pos: Vector2, color: Color) -> Control:
	var tile := Control.new()
	tile.set_script(load(TOUCH))
	tile.position = pos
	tile.size = Vector2(14, 12)
	view.add_child(tile)
	var ink := ColorRect.new()
	ink.color = color
	ink.size = tile.size
	ink.mouse_filter = Control.MOUSE_FILTER_IGNORE
	tile.add_child(ink)
	return tile


func _dragged(tile: Control, target: Vector2, delta: Vector2, ratio: Vector2) -> bool:
	var at: Vector2 = tile.call("touch_point")
	var relative: Vector2 = tile.call("touch_delta")
	var raw: Vector2 = tile.call("touch_raw")
	return at.distance_to(target * ratio - tile.position) < 0.001 \
		and relative.distance_to(delta * ratio) < 0.001 and raw.distance_to(delta) < 0.001


func run(root: Window) -> bool:
	var keys := await _keyboard(root)
	var host := SubViewportContainer.new()
	host.position = Vector2(40, 30)
	host.stretch = true
	host.size = Vector2(323, 163)
	host.stretch_shrink = 4
	host.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	root.add_child(host)
	var view := SubViewport.new()
	host.add_child(view)
	var a := _tile(view, Vector2(66, 28), Color.GREEN)
	var b := _tile(view, Vector2(4, 3), Color.BLUE)
	for i in 4:
		await RenderingServer.frame_post_draw
		await root.get_tree().process_frame
	var edge := host.size - Vector2.ONE
	var other := Vector2(36, 32)
	var ratio := Vector2(view.size) / host.size
	var image := root.get_texture().get_image()
	var drawn := image != null and not image.is_empty() \
		and Rect2i(Vector2i.ZERO, image.get_size()).has_point(Vector2i(host.position + edge)) \
		and Rect2i(Vector2i.ZERO, image.get_size()).has_point(Vector2i(host.position + other)) \
		and image.get_pixelv(Vector2i(host.position + edge)).g > 0.9 \
		and image.get_pixelv(Vector2i(host.position + other)).b > 0.9 \
		and image.save_png("user://export_input.png") == OK
	_send(root, 2, host.position + edge, "down")
	_send(root, 7, host.position + other, "down")
	var down: bool = a.call("touch_state") == "1:2:down" and b.call("touch_state") == "1:7:down"
	_send(root, 2, host.position + other, "drag", other - edge)
	_send(root, 7, host.position + edge, "drag", edge - other)
	var drag: bool = a.call("touch_state") == "2:2:drag" and b.call("touch_state") == "2:7:drag" \
		and _dragged(a, other, other - edge, ratio) and _dragged(b, edge, edge - other, ratio)
	_send(root, 7, host.position + edge, "cancel")
	_send(root, 2, host.position + other, "up")
	var end: bool = a.call("touch_state") == "3:2:up" and b.call("touch_state") == "3:7:cancel"
	host.free()
	print("EXPORT_INPUT keyboard=", keys, " drawn=", drawn, " down=", down, " drag=", drag, " finish=", end)
	return keys and drawn and down and drag and end
