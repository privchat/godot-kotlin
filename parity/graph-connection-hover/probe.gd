extends SceneTree

const FIXTURE := "res://scripts/kotlin_graph_connection_snapshots.kt"
const RED := Color.RED
const BLUE := Color.BLUE


func _initialize() -> void:
	_run.call_deferred()


func _add_node(graph: GraphEdit, id: String, at: Vector2) -> GraphNode:
	var item := GraphNode.new()
	item.name = id
	item.title = id
	item.position_offset = at
	item.size = Vector2(100, 50)
	var label := Label.new()
	label.text = "Value"
	item.add_child(label)
	item.set_slot(0, true, 1, BLUE, true, 1, BLUE)
	graph.add_child(item)
	return item


func _move(at: Vector2) -> void:
	var event := InputEventMouseMotion.new()
	event.device = 512
	event.window_id = root.get_window_id()
	event.position = root.get_final_transform() * at
	event.global_position = event.position
	event.relative = Vector2(8, 8)
	Input.parse_input_event(event)
	Input.flush_buffered_events()


func _settle() -> void:
	for step in range(4):
		await RenderingServer.frame_post_draw
		await process_frame


func _image(file: String) -> Image:
	var frame := root.get_texture().get_image()
	if frame == null or frame.is_empty():
		return null
	return frame if frame.save_png(OS.get_environment("GRAPH_HOVER_LOGS").path_join(file)) == OK else null


static func _color(frame: Image, at: Vector2, expected: Color) -> bool:
	if frame == null or frame.is_empty() or not Rect2(Vector2.ZERO, frame.get_size()).has_point(at):
		return false
	var center := Vector2i(at)
	for offset in [Vector2i.ZERO, Vector2i(0, 1), Vector2i(0, -1)]:
		if not Rect2i(Vector2i.ZERO, frame.get_size()).has_point(center + offset):
			continue
		var pixel := frame.get_pixelv(center + offset)
		if pixel.is_equal_approx(expected):
			return true
	return false


func _nearest(fixture: Resource, graph: GraphEdit, at: Vector2) -> String:
	return fixture.call("nearest", graph.get_instance_id(), at, 4.0)


func _run() -> void:
	var script := load(FIXTURE) as Script
	var fixture := script.new() as Resource if script and script.can_instantiate() else null
	if not fixture:
		quit(1)
		return
	var graph := GraphEdit.new()
	graph.size = Vector2(440, 245)
	graph.show_grid = false
	graph.minimap_enabled = false
	graph.show_menu = false
	graph.connection_lines_curvature = 0.0
	graph.add_theme_color_override("connection_hover_tint_color", RED)
	graph.add_theme_constant_override("connection_hover_thickness", 50)
	root.add_child(graph)
	var a := _add_node(graph, "SourceA", Vector2(24, 42))
	var b := _add_node(graph, "SourceB", Vector2(24, 142))
	_add_node(graph, "TargetA", Vector2(310, 42))
	var target_b := _add_node(graph, "TargetB", Vector2(310, 142))
	var created := graph.connect_node("SourceA", 0, "TargetA", 0) == OK and graph.connect_node("SourceB", 0, "TargetB", 0) == OK
	await _settle()
	var at := Vector2(215, a.position.y + a.get_output_port_position(0).y)
	_move(at)
	await _settle()
	var first_hit := _nearest(fixture, graph, at).begins_with("SourceA:")
	var initial_red := _color(_image("initial.png"), at, RED)
	var pointer := root.get_mouse_position()
	graph.scroll_offset = Vector2(0, b.position_offset.y - a.position_offset.y)
	await _settle()
	var second_hit := _nearest(fixture, graph, at).begins_with("SourceB:")
	var moved_image := _image("scrolled.png")
	var switched := _color(moved_image, at, RED)
	var old_blue := _color(moved_image, at, BLUE)
	var stationary := root.get_mouse_position() == pointer
	print("GRAPH_HOVER initial_hit=", first_hit, " initial_color=", initial_red,
		" scrolled_hit=", second_hit, " scrolled_highlight=", switched, " stationary=", stationary)
	var before := "--expect-stale" in OS.get_cmdline_user_args()
	var passed := created and first_hit and initial_red and second_hit and stationary
	if before:
		passed = passed and old_blue and not switched
	else:
		var wires := graph.get_node("_connection_layer").get_children()
		var second_cable: Line2D = wires[1]
		var scroll := graph.scroll_offset
		graph.zoom = 1.25
		await _settle()
		var zoom_miss := _nearest(fixture, graph, at).is_empty() and second_cable.gradient.get_color(0) == BLUE
		var zoom_image := _image("zoom.png") != null
		graph.zoom = 1.0
		graph.scroll_offset = scroll
		await _settle()
		var restored := _nearest(fixture, graph, at).begins_with("SourceB:") and second_cable.gradient.get_color(0) == RED
		b.position_offset.y += 34
		target_b.position_offset.y += 34
		await _settle()
		var moved := _nearest(fixture, graph, at).is_empty() and second_cable.gradient.get_color(0) == BLUE
		var moved_capture := _image("moved.png") != null
		b.position_offset.y -= 34
		target_b.position_offset.y -= 34
		await _settle()
		var moved_back := _nearest(fixture, graph, at).begins_with("SourceB:") and second_cable.gradient.get_color(0) == RED
		graph.disconnect_node("SourceB", 0, "TargetB", 0)
		await _settle()
		var removed := not is_instance_valid(second_cable) and _nearest(fixture, graph, at).is_empty()
		var removed_capture := _image("removed.png") != null
		var held := root.get_mouse_position() == pointer
		print("GRAPH_HOVER_LAYOUT zoom=", zoom_miss and zoom_image, " restored=", restored,
			" moved=", moved and moved_capture, " moved_back=", moved_back,
			" removed=", removed and removed_capture, " stationary=", held)
		passed = passed and switched and zoom_miss and zoom_image and restored and moved and moved_capture
		passed = passed and moved_back and restored and removed and removed_capture and held

	var graph_id := graph.get_instance_id()
	graph.free()
	fixture = null
	await process_frame
	var released := not is_instance_id_valid(graph_id)
	print("GRAPH_HOVER_RESULT passed=", passed, " released=", released)
	quit(0 if passed and released else 1)
