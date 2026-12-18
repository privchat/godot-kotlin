extends SceneTree

var checks := 0
var failed := 0


func check(value: bool, label: String) -> void:
	checks += 1
	if not value:
		failed += 1
		print("FAIL ", label)


func _initialize() -> void:
	var sizes := {
		"viewport-render-target": Vector2i(111, 21),
		"compositor-callback": Vector2i(11, 11),
		"surface-material-slots": Vector2i(480, 240),
		"xr-vrs-metal": Vector2i(320, 180)
	}
	for key in sizes:
		var probe := load("res://%s/probe.gd" % key) as Script
		var size: Vector2i = sizes[key]
		check(not probe.call("_frame_fits", null), key + " null")
		check(not probe.call("_frame_fits", Image.new()), key + " empty")
		for delta in [Vector2i.ZERO, Vector2i.LEFT, Vector2i.UP]:
			var frame := Image.create_empty(size.x + delta.x, size.y + delta.y, false, Image.FORMAT_RGBA8)
			check(probe.call("_frame_fits", frame) == (delta == Vector2i.ZERO), key + str(delta))
	var edge := load("res://subviewport-stretch/probe.gd") as Script
	var touch := load("res://subviewport-touch/probe.gd") as Script
	var graph := load("res://graph-connection-hover/probe.gd") as Script
	var resize := load("res://touch-resize/probe.gd") as Script
	for blank in [null, Image.new()]:
		check(not edge.call("_edge_pixel", blank, Vector2.ZERO), "blank edge")
		check(not touch.call("_touch_pixels", blank, Vector2.ZERO, Vector2.ONE), "blank touch")
		check(not graph.call("_color", blank, Vector2.ZERO, Color.BLACK), "blank graph")
	var image := Image.create_empty(2, 2, false, Image.FORMAT_RGBA8)
	image.fill(Color.BLUE)
	image.set_pixel(1, 1, Color.GREEN)
	check(edge.call("_edge_pixel", image, Vector2.ONE), "last pixel")
	check(touch.call("_touch_pixels", image, Vector2.ONE, Vector2.ZERO), "two tiles")
	check(graph.call("_color", image, Vector2.RIGHT, Color.GREEN), "adjacent")
	check(not graph.call("_color", image, Vector2.ONE, Color.RED), "bottom edge miss")
	check(resize.call("_tile_bounds", image, Vector2i.ZERO, Vector2i.ONE), "tile")
	check(not resize.call("_tile_bounds", image, Vector2i.ONE, Vector2i.ZERO), "inverted")
	for outside in [Vector2(-0.1, 0), Vector2(0, -1), Vector2(2, 1), Vector2(0, 2)]:
		check(not edge.call("_edge_pixel", image, outside), "edge")
		check(not touch.call("_touch_pixels", image, Vector2.ONE, outside), "second")
		check(not touch.call("_touch_pixels", image, outside, Vector2.ZERO), "first")
		check(not graph.call("_color", image, outside, Color.BLUE), "graph")
		check(not resize.call("_tile_bounds", image, Vector2i.ZERO, Vector2i(outside.floor())), "resize")
	var packaged := preload("res://export_input.gd")
	var tree := Engine.get_main_loop() as SceneTree
	await tree.process_frame
	var viewport := SubViewport.new()
	tree.root.add_child(viewport)
	viewport.size_2d_override = Vector2i(480, 270)
	viewport.size_2d_override_stretch = true
	var host := SubViewportContainer.new()
	viewport.add_child(host)
	host.position = Vector2(40, 30)
	var tiles := Image.create_empty(960, 540, false, Image.FORMAT_RGBA8)
	var edge_point := Vector2(322, 162)
	var other_point := Vector2(36, 32)
	for scale in [1.0, 1.5, 2.0]:
		viewport.size = Vector2i(Vector2(480, 270) * scale)
		var projection := packaged._capture_transform(host)
		check((projection * edge_point).is_equal_approx(Vector2(362, 192) * scale), "viewport stretch")
		viewport.canvas_transform = Transform2D.IDENTITY.translated(Vector2(2, 3))
		viewport.global_canvas_transform = Transform2D.IDENTITY.translated(Vector2(4, 5))
		check((packaged._capture_transform(host) * edge_point).is_equal_approx(Vector2(368, 200) * scale), "canvas offsets")
		for script in [touch, resize, edge]:
			var projected: Transform2D = script.call("_texture_transform", host)
			check((projected * edge_point).is_equal_approx(Vector2(368, 200) * scale), "standalone canvas offsets")
		viewport.canvas_transform = Transform2D.IDENTITY
		viewport.global_canvas_transform = Transform2D.IDENTITY
		tiles.fill(Color.WHITE)
		check(not packaged._tiles_visible(tiles, projection, edge_point, other_point), "white frame")
		check(not touch.call("_touch_pixels", tiles, projection * edge_point, projection * other_point), "white standalone")

		tiles.set_pixelv(Vector2i(Vector2(362, 192) * scale), Color.GREEN)
		tiles.set_pixelv(Vector2i(Vector2(76, 62) * scale), Color.BLUE)
		check(packaged._tiles_visible(tiles, projection, edge_point, other_point), "projected tiles")
		check(touch.call("_touch_pixels", tiles, projection * edge_point, projection * other_point), "standalone projected")
		check(edge.call("_edge_pixel", tiles, projection * edge_point), "standalone green")

		check(not packaged._tiles_visible(tiles, projection, other_point, edge_point), "swapped")
		tiles.set_pixelv(Vector2i(Vector2(76, 62) * scale), Color(0, 0, 1, 0))
		check(not packaged._tiles_visible(tiles, projection, edge_point, other_point), "transparent")
	check(not packaged._tiles_visible(null, Transform2D.IDENTITY, edge_point, other_point), "missing frame")
	check(not packaged._tiles_visible(image, Transform2D.IDENTITY, Vector2(-0.1, 0), Vector2.ZERO), "negative")
	check(not packaged._tiles_visible(image, Transform2D.IDENTITY, Vector2.ONE, Vector2(2, 0)), "past edge")
	viewport.size = Vector2i(960, 540)
	host.size = Vector2(180, 90)
	host.position = Vector2(250, 30)
	host.rotation_degrees = 90
	var tile := Control.new()
	tile.size = Vector2(14, 12)
	tile.position = Vector2(166, 78)
	var rect: Rect2 = resize.call("_tile_rect", host, tile, Vector2(180, 90))
	check(rect.is_equal_approx(Rect2(320, 392, 24, 28)), "rotated green at double scale")
	tile.position = Vector2(6, 5)
	rect = resize.call("_tile_rect", host, tile, Vector2(180, 90))
	check(rect.is_equal_approx(Rect2(466, 72, 24, 28)), "rotated blue at double scale")
	tile.free()
	viewport.free()
	print("CAPTURE_BOUNDS checks=", checks, " failures=", failed)
	quit(0 if failed == 0 and checks == 93 else 1)
