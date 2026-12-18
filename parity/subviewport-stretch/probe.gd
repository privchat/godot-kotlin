extends SceneTree

const FIXTURE := "res://scripts/kotlin_keyboard_focus_routes.kt"
var clicks := 0


func _initialize() -> void:
	_run.call_deferred()


func _input_at(point: Vector2) -> void:
	for index in range(3):
		var event: InputEventMouse
		if index == 0:
			event = InputEventMouseMotion.new()
		else:
			var mouse := InputEventMouseButton.new()
			mouse.button_index = MOUSE_BUTTON_LEFT
			mouse.pressed = index == 1
			mouse.button_mask = MOUSE_BUTTON_MASK_LEFT if mouse.pressed else 0
			event = mouse
		event.device = 512
		event.window_id = root.get_window_id()
		event.position = root.get_final_transform() * point
		event.global_position = event.position
		Input.parse_input_event(event)
		Input.flush_buffered_events()


func _case(host: SubViewportContainer, view: SubViewport, tile: ColorRect, fixture: Node,
		dim: Vector2i, shrink: int, label: String, miss: bool) -> bool:
	host.size = dim
	host.stretch_shrink = shrink
	view.gui_release_focus()
	_input_at(Vector2(4, 4))
	await process_frame
	tile.position = Vector2(view.size) - tile.size
	for frame in range(4):
		await RenderingServer.frame_post_draw
		await process_frame
	var point := host.position + host.size - Vector2.ONE
	var image := root.get_texture().get_image()
	var drawn := _edge_pixel(image, _texture_transform(host) * (host.size - Vector2.ONE))
	var saved := image != null and not image.is_empty() and image.save_png(OS.get_environment("VIEW_EDGE_LOGS").path_join(label + ".png")) == OK
	var projected := view.get_screen_transform() * Vector2(view.size)
	var expected := root.get_screen_transform() * (host.position + host.size)
	var aligned := projected.distance_to(expected) < 0.01
	var count := int(fixture.call("focus_count"))
	var pressed := clicks
	_input_at(point)
	var hover := view.gui_get_hovered_control() == tile
	var hit := clicks == pressed + 1
	var focused := view.gui_get_focus_owner() == tile and int(fixture.call("focus_count")) == count + 1
	print("VIEW_EDGE ", label, " drawn=", drawn, " aligned=", aligned, " hover=", hover, " click=", hit, " focus=", focused)
	var current := clicks
	_input_at(point + Vector2(2, 2))
	var outside := clicks == current and view.gui_get_hovered_control() == null
	return saved and outside and drawn and aligned == (not miss) and hover == (not miss) and hit == (not miss) and focused == (not miss)


func _run() -> void:
	var script := load(FIXTURE) as Script
	var fixture := script.new() as Node if script and script.can_instantiate() else null
	if not fixture:
		quit(1)
		return
	root.add_child(fixture)
	var host := SubViewportContainer.new()
	host.position = Vector2(40, 30)
	host.stretch = true
	host.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	root.add_child(host)
	var view := SubViewport.new()
	host.add_child(view)
	var tile := ColorRect.new()
	tile.size = Vector2(14, 12)
	tile.color = Color.GREEN
	tile.focus_mode = Control.FOCUS_ALL
	view.add_child(tile)
	fixture.call("watch_focus", tile)
	tile.gui_input.connect(func(event):
		if event is InputEventMouseButton and event.pressed:
			clicks += 1)
	var before := "--expect-stale" in OS.get_cmdline_user_args()
	var ok := await _case(host, view, tile, fixture, Vector2i(320, 160), 4, "exact", false)
	ok = await _case(host, view, tile, fixture, Vector2i(323, 163), 4, "both", before) and ok
	ok = await _case(host, view, tile, fixture, Vector2i(362, 180), 3, "right", before) and ok
	ok = await _case(host, view, tile, fixture, Vector2i(360, 182), 3, "bottom", before) and ok
	ok = await _case(host, view, tile, fixture, Vector2i(361, 181), 1, "reset", false) and ok
	var ids := [host.get_instance_id(), view.get_instance_id(), tile.get_instance_id(), fixture.get_instance_id()]
	host.free()
	fixture.free()
	await process_frame
	var released: bool = ids.all(func(id): return not is_instance_id_valid(id))
	print("VIEW_EDGE_RESULT passed=", ok, " released=", released)
	quit(0 if ok and released else 1)


static func _edge_pixel(image: Image, point: Vector2) -> bool:
	if image == null or image.is_empty() or not Rect2(Vector2.ZERO, image.get_size()).has_point(point):
		return false
	var pixel := image.get_pixelv(Vector2i(point))
	return pixel.g > 0.9 and pixel.r < 0.1 and pixel.b < 0.1 and pixel.a > 0.9


static func _texture_transform(host: Control) -> Transform2D:
	var viewport := host.get_viewport()
	return viewport.get_stretch_transform() * viewport.global_canvas_transform * host.get_global_transform_with_canvas()
