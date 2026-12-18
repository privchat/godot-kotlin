extends SceneTree

const FIXTURE := "res://scripts/kotlin_touch_surface.kt"


var gpu := false


func _initialize() -> void:
	_run.call_deferred()


func _surface(script: Script, view: SubViewport, at: Vector2, color: Color) -> Control:
	var tile := script.new() as Control
	view.add_child(tile)
	tile.position = at
	tile.size = Vector2(14, 12)
	var ink := ColorRect.new()
	ink.size = tile.size
	ink.color = color
	ink.mouse_filter = Control.MOUSE_FILTER_IGNORE
	tile.add_child(ink)
	return tile


func _send(finger: int, point: Vector2, phase: String, delta := Vector2.ZERO) -> void:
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


func _state(tile: Control, expected: String, at: Vector2) -> bool:
	var actual: String = tile.call("touch_state")
	var point: Vector2 = tile.call("touch_point")
	if actual != expected or point.distance_to(at) > 0.001:
		print("Mismatch ", actual, " vs ", expected, " at ", point, " vs ", at)
		return false
	return true


func _motion(tile: Control, delta: Vector2, ratio: Vector2) -> bool:
	var local: Vector2 = tile.call("touch_delta")
	var raw: Vector2 = tile.call("touch_raw")
	return local.distance_to(delta * ratio) < 0.001 and raw.distance_to(delta) < 0.001


func _frame(step: String, host: SubViewportContainer, a: Control, b: Control) -> bool:
	await process_frame
	if not gpu:
		return true
	await RenderingServer.frame_post_draw
	await process_frame
	await RenderingServer.frame_post_draw
	var image := root.get_texture().get_image()
	if image == null or image.is_empty():
		return false
	var viewport_size := Vector2(a.get_viewport().size)
	for tile in [a, b]:
		var rect := _tile_rect(host, tile, viewport_size)
		var corner := Vector2i(rect.position.round())
		var last := Vector2i(rect.end.round()) - Vector2i.ONE
		var ink: Color = tile.get_child(0).color
		if not _tile_bounds(image, corner, last):
			return false
		if image.get_pixelv(corner) != ink or image.get_pixelv(last) != ink:
			print("Pixel mismatch ", step, " ", corner, " ", last, " ", image.get_pixelv(corner))
			return false
	return image.save_png(OS.get_environment("RESIZE_UI_LOGS").path_join(step + ".png")) == OK


func _report(step: String, a: Control, b: Control) -> void:
	print("RESIZE_UI step=", step, " a=", a.call("touch_state"), " b=", b.call("touch_state"))


func _run() -> void:
	gpu = DisplayServer.get_name() != "headless"
	var script := load(FIXTURE) as Script
	var host := SubViewportContainer.new()
	var mapped := "--mapped" in OS.get_cmdline_user_args()
	if mapped:
		host.set_script(load("res://stretch_touch.gd"))
	host.stretch = true
	host.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	host.position = Vector2(40, 30)
	host.size = Vector2(323, 163) if mapped else Vector2(320, 160)
	host.stretch_shrink = 4
	root.add_child(host)
	var view := SubViewport.new()
	host.add_child(view)
	var a := _surface(script, view, Vector2(66, 28), Color.GREEN)
	var b := _surface(script, view, Vector2(4, 3), Color.BLUE)
	await process_frame
	var ok := view.size == Vector2i(80, 40)
	var first := Vector2(362, 192) if mapped else Vector2(359, 189)
	var second := Vector2(76, 62)
	_send(2, first, "down")
	_send(7, second, "down")
	var ratio := Vector2(80, 40) / host.size
	ok = _state(a, "1:2:down", (first - host.position) * ratio - a.position) and ok
	ok = _state(b, "1:7:down", (second - host.position) * ratio - b.position) and ok
	_report("down", a, b)
	ok = await _frame("down", host, a, b) and ok

	# Keep both grabs across the layout change. Drag onto the opposite control.
	host.position = Vector2(24, 18)
	host.size = Vector2(360, 180)
	host.stretch_shrink = 3
	a.position = Vector2(106, 48)
	b.position = Vector2(6, 5)
	await process_frame
	var left := Vector2(57, 48)
	var right := Vector2(375, 192)
	_send(2, left, "drag", left - first)
	_send(7, right, "drag", right - second)
	ok = view.size == Vector2i(120, 60) and ok
	ok = _state(a, "2:2:drag", Vector2(-95, -38)) and _motion(a, left - first, Vector2.ONE / 3) and ok
	ok = _state(b, "2:7:drag", Vector2(111, 53)) and _motion(b, right - second, Vector2.ONE / 3) and ok
	_report("cross", a, b)
	ok = await _frame("cross", host, a, b) and ok

	_send(7, right, "cancel")
	ok = _state(b, "3:7:cancel", Vector2(111, 53)) and ok
	b.get_child(0).color = Color.RED
	_report("cancel", a, b)
	ok = await _frame("cancel", host, a, b) and ok

	# Reuse 7 on A while 2 still owns A. Lifting 2 must not drop 7.
	_send(7, right, "down")
	ok = _state(a, "3:7:down", Vector2(11, 10)) and ok
	_send(2, left, "up")
	ok = _state(a, "4:2:up", Vector2(-95, -38)) and ok
	a.get_child(0).color = Color.YELLOW
	_report("reuse", a, b)
	ok = await _frame("reuse", host, a, b) and ok

	host.size = Vector2(360, 180)
	host.stretch_shrink = 2
	a.position = Vector2(166, 78)
	await process_frame
	_send(7, left, "drag", left - right)
	ok = _state(a, "5:7:drag", Vector2(-149.5, -63)) and _motion(a, left - right, Vector2.ONE / 2) and ok
	_send(7, left, "up")
	ok = _state(a, "6:7:up", Vector2(-149.5, -63)) and _state(b, "3:7:cancel", Vector2(111, 53)) and ok
	ok = view.size == Vector2i(180, 90) and ok
	_report("finish", a, b)
	ok = await _frame("finish", host, a, b) and ok
	# Capture both, then rotate the container clockwise and cross the fingers.
	_send(2, Vector2(368, 184), "down")
	_send(7, Vector2(46, 38), "down")
	ok = _state(a, "7:2:down", Vector2(6, 5)) and _state(b, "4:7:down", Vector2(5, 5)) and ok
	host.stretch_shrink = 1
	host.size = Vector2(180, 90)
	host.rotation_degrees = 90
	host.position = Vector2(250, 30)
	await process_frame
	_send(2, Vector2(240, 41), "drag", Vector2(-128, -143))
	_send(7, Vector2(167, 202), "drag", Vector2(121, 164))
	ok = _state(a, "8:2:drag", Vector2(-155, -68)) and _state(b, "5:7:drag", Vector2(166, 78)) and ok
	ok = (a.call("touch_delta") as Vector2).distance_to(Vector2(-143, 128)) < 0.001 and ok
	ok = (b.call("touch_delta") as Vector2).distance_to(Vector2(164, -121)) < 0.001 and ok
	ok = a.call("touch_raw") == Vector2(-128, -143) and b.call("touch_raw") == Vector2(121, 164) and ok
	_report("rotate", a, b)
	ok = await _frame("rotate", host, a, b) and ok
	_send(2, Vector2(240, 41), "up")
	_send(7, Vector2(167, 202), "cancel")
	_send(2, Vector2(240, 41), "down")
	_send(7, Vector2(167, 202), "down")
	ok = _state(a, "10:7:down", Vector2(6, 5)) and _state(b, "7:2:down", Vector2(5, 5)) and ok
	_send(2, Vector2(240, 41), "up")
	_send(7, Vector2(167, 202), "up")
	ok = _state(a, "11:7:up", Vector2(6, 5)) and _state(b, "8:2:up", Vector2(5, 5)) and ok
	_report("retarget", a, b)
	a.get_child(0).color = Color.GREEN
	b.get_child(0).color = Color.BLUE
	ok = await _frame("retarget", host, a, b) and ok
	var ids := [host.get_instance_id(), view.get_instance_id(), a.get_instance_id(), b.get_instance_id()]
	host.free()
	await process_frame
	var released := ids.all(func(id): return not is_instance_id_valid(id))
	print("RESIZE_UI_RESULT passed=", ok, " released=", released)
	quit(0 if ok and released else 1)


static func _tile_bounds(image: Image, corner: Vector2i, last: Vector2i) -> bool:
	var bounds := Rect2i(Vector2i.ZERO, image.get_size())
	return bounds.has_point(corner) and bounds.has_point(last) and last.x >= corner.x and last.y >= corner.y


static func _texture_transform(host: Control) -> Transform2D:
	var viewport := host.get_viewport()
	return viewport.get_stretch_transform() * viewport.global_canvas_transform * host.get_global_transform_with_canvas()


static func _tile_rect(host: SubViewportContainer, tile: Control, viewport_size: Vector2) -> Rect2:
	var scale := host.size / viewport_size
	return _texture_transform(host) * Rect2(tile.position * scale, tile.size * scale)
