extends SceneTree

const FIXTURE := "res://scripts/kotlin_touch_surface.kt"


var released := true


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


func _case(script: Script, dim: Vector2i, shrink: int, label: String, miss: bool) -> bool:
	var host := SubViewportContainer.new()
	if "--mapped" in OS.get_cmdline_user_args():
		host.set_script(load("res://stretch_touch.gd"))
	host.position = Vector2(40, 30)
	host.stretch = true
	host.size = dim
	host.stretch_shrink = shrink
	host.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	root.add_child(host)
	var view := SubViewport.new()
	host.add_child(view)
	var a := _surface(script, view, Vector2(view.size) - Vector2(14, 12), Color.GREEN)
	var b := _surface(script, view, Vector2(4, 3), Color.BLUE)
	var headless := DisplayServer.get_name() == "headless"
	for frame in range(4):
		if not headless:
			await RenderingServer.frame_post_draw
		await process_frame
	var edge := host.size - Vector2.ONE
	var other := Vector2(9, 8) * shrink
	var ratio := Vector2.ONE / shrink if miss else Vector2(view.size) / host.size
	var drawn := false
	var saved := false
	if not headless:
		var image := root.get_texture().get_image()
		var projection := _texture_transform(host)
		drawn = _touch_pixels(image, projection * edge, projection * other)
		saved = image != null and not image.is_empty() and image.save_png(OS.get_environment("TOUCH_PAIR_LOGS").path_join(label + ".png")) == OK
	_send(2, host.position + edge, "down")
	_send(7, host.position + other, "down")
	var start := _state(b, "1:7:down", other * ratio - b.position)
	var edge_hit: bool = a.call("touch_state") == "1:2:down"
	if not miss:
		start = _state(a, "1:2:down", edge * ratio - a.position) and start
		_send(2, host.position + other, "drag", other - edge)
	_send(7, host.position + edge, "drag", edge - other)
	var drag := _state(b, "2:7:drag", edge * ratio - b.position) and _motion(b, edge - other, ratio)
	if not miss:
		drag = _state(a, "2:2:drag", other * ratio - a.position) and _motion(a, other - edge, ratio) and drag
	_send(7, host.position + edge, "cancel")
	_send(2, host.position + other, "up")
	var finish := _state(b, "3:7:cancel", edge * ratio - b.position)
	if miss:
		finish = a.call("touch_state") == "0:-1:" and finish
	else:
		finish = _state(a, "3:2:up", other * ratio - a.position) and finish
	# Reuse the cancelled index on empty space. No surface may receive a stale release.
	_send(7, host.position + host.size / 2, "down")
	_send(7, host.position + other, "up")
	finish = b.call("touch_state") == "3:7:cancel" and finish
	print("TOUCH_PAIR ", label, " drawn=", drawn, " edge=", edge_hit, " start=", start,
		" drag=", drag, " finish=", finish)
	var ids := [host.get_instance_id(), view.get_instance_id(), a.get_instance_id(), b.get_instance_id()]
	host.free()
	await process_frame
	released = released and ids.all(func(id): return not is_instance_id_valid(id))
	return (headless or (drawn and saved)) \
		and edge_hit != miss and start and drag and finish


func _run() -> void:
	var script := load(FIXTURE) as Script
	if not script or not script.can_instantiate():
		quit(1)
		return
	var before := "--expect-stale" in OS.get_cmdline_user_args()
	var ok := await _case(script, Vector2i(320, 160), 4, "exact", false)
	ok = await _case(script, Vector2i(323, 163), 4, "both", before) and ok
	ok = await _case(script, Vector2i(362, 180), 3, "right", before) and ok
	ok = await _case(script, Vector2i(360, 182), 3, "bottom", before) and ok
	ok = await _case(script, Vector2i(361, 181), 1, "unit", false) and ok
	print("TOUCH_PAIR_RESULT passed=", ok, " released=", released)
	quit(0 if ok and released else 1)


static func _touch_pixels(image: Image, edge: Vector2, other: Vector2) -> bool:
	if image == null or image.is_empty():
		return false
	var bounds := Rect2(Vector2.ZERO, image.get_size())
	if not bounds.has_point(edge) or not bounds.has_point(other):
		return false
	var a := image.get_pixelv(Vector2i(edge))
	var b := image.get_pixelv(Vector2i(other))
	return a.g > 0.9 and a.r < 0.1 and a.b < 0.1 and a.a > 0.9 \
		and b.b > 0.9 and b.r < 0.1 and b.g < 0.1 and b.a > 0.9


static func _texture_transform(host: Control) -> Transform2D:
	var viewport := host.get_viewport()
	return viewport.get_stretch_transform() * viewport.global_canvas_transform * host.get_global_transform_with_canvas()
