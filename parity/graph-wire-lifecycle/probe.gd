extends SceneTree

const FIXTURE := "res://scripts/kotlin_graph_connection_snapshots.kt"
const BLUE := Color.BLUE
const SAVED := "Start:0→End:0:true"


func _initialize() -> void:
	_run.call_deferred()


func _port(node: GraphNode, input_enabled: bool) -> void:
	node.set_slot(0, input_enabled, 1, BLUE, true, 1, BLUE)


func _add_node(graph: GraphEdit, name_value: String, at: Vector2) -> GraphNode:
	var item := GraphNode.new()
	item.name = name_value
	item.title = name_value
	item.position_offset = at
	item.size = Vector2(100, 55)
	var label := Label.new()
	label.text = "Value"
	item.add_child(label)
	_port(item, true)
	graph.add_child(item)
	return item


func _frame(tag: String) -> Image:
	for step in range(4):
		await RenderingServer.frame_post_draw
		await process_frame
	var frame := root.get_texture().get_image()
	if frame == null or frame.is_empty():
		return null
	return frame if frame.save_png(OS.get_environment("GRAPH_WIRE_LOGS").path_join(tag + ".png")) == OK else null


func _has_blue(frame: Image, rect: Rect2i) -> bool:
	if frame == null:
		return false
	var bounds := rect.intersection(Rect2i(Vector2i.ZERO, frame.get_size()))
	for y in range(bounds.position.y, bounds.end.y):
		for x in range(bounds.position.x, bounds.end.x):
			var pixel := frame.get_pixel(x, y)
			if pixel.b > pixel.r + 0.23 and pixel.b > pixel.g + 0.23:
				return true
	return false


func _read_state(fixture: Resource, graph: GraphEdit, line: Line2D, at: Vector2, tag: String) -> Array[bool]:
	var frame := await _frame(tag)
	var id := graph.get_instance_id()
	var around := Rect2(at - Vector2(8, 5), Vector2(16, 10))
	var point: bool = fixture.call("nearest", id, at, 4.0) == SAVED
	var rect_ok: bool = fixture.call("capture_rect", id, around)
	var rect: bool = rect_ok and Array(fixture.call("saved_rows")) == [SAVED]
	var rows: bool = Array(fixture.call("all_rows", id)) == [SAVED]
	var wire := _has_blue(frame, Rect2i(around))
	var minimap: Control = graph.get_node("_top_layer/_minimap")
	var miniature := _has_blue(frame, Rect2i(minimap.get_global_rect()))
	var live := is_instance_valid(line) and line.visible
	print("GRAPH_WIRE_STATE ", tag, " stored=", rows, " point=", point, " rect=", rect, " visible=", live,
		" wire=", wire, " mini=", miniature, " captured=", frame != null)
	return [rows, point, rect, live, wire, miniature, frame != null]


func _run() -> void:
	var script := load(FIXTURE) as Script
	var fixture := script.new() as Resource if script and script.can_instantiate() else null
	if not fixture:
		quit(1)
		return
	var graph := GraphEdit.new()
	graph.size = Vector2(446, 250)
	graph.show_grid = false
	graph.show_menu = false
	graph.minimap_size = Vector2(130, 100)
	graph.minimap_opacity = 1.0
	graph.connection_lines_curvature = 0.0
	root.add_child(graph)
	var source := _add_node(graph, "Start", Vector2(24, 45))
	var target := _add_node(graph, "End", Vector2(310, 45))
	var connected := graph.connect_node("Start", 0, "End", 0, true) == OK
	await RenderingServer.frame_post_draw
	await process_frame
	var at := Vector2(210, source.position.y + source.get_output_port_position(0).y)
	var line: Line2D = graph.get_node("_connection_layer").get_child(0)
	var initial := await _read_state(fixture, graph, line, at, "initial")
	graph.remove_child(target)
	var missing := await _read_state(fixture, graph, line, at, "missing")
	graph.add_child(target)
	var restored := await _read_state(fixture, graph, line, at, "restored")

	var before := "--expect-stale-geometry" in OS.get_cmdline_user_args()
	var passed := connected and initial.all(func(value: bool) -> bool: return value)
	passed = passed and restored.all(func(value: bool) -> bool: return value)
	var suspended := [true, false, false, false, false, false, true]
	_port(target, false)
	var portless := await _read_state(fixture, graph, line, at, "portless")
	_port(target, true)
	var reopened := await _read_state(fixture, graph, line, at, "reopened")
	if before:
		passed = passed and missing[0] and not missing[1] and missing[2] and missing[3] and missing[4] and missing[6]
		passed = passed and portless[0] and not portless[1] and portless[3] and portless[6]
	else:
		passed = passed and missing == suspended and portless == suspended
	passed = passed and reopened.all(func(value: bool) -> bool: return value)

	var graph_id := graph.get_instance_id()
	var line_id := line.get_instance_id()
	graph.free()
	fixture = null
	await process_frame
	var released := not is_instance_id_valid(graph_id) and not is_instance_id_valid(line_id)
	print("GRAPH_WIRE_RESULT passed=", passed, " released=", released)
	quit(0 if passed and released else 1)
