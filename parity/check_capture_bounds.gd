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
	print("CAPTURE_BOUNDS checks=", checks, " failures=", failed)
	quit(0 if failed == 0 and checks == 52 else 1)
