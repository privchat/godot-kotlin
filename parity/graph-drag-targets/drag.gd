extends RefCounted

var root: Window
var output: String

class CallbackGraph extends GraphEdit:
	var on_hover: Callable

	func _is_node_hover_valid(_from: StringName, _from_port: int, _to: StringName, _to_port: int) -> bool:
		if on_hover.is_valid():
			var pending := on_hover
			on_hover = Callable()
			pending.call()
		return true


func _add_node(graph: GraphEdit, id: String, at: Vector2) -> GraphNode:
	var item := GraphNode.new()
	item.name = id
	item.title = id
	item.position_offset = at
	item.size = Vector2(100, 50)
	var label := Label.new()
	label.text = "Value"
	item.add_child(label)
	item.set_slot(0, true, 1, Color.BLUE, true, 1, Color.BLUE)
	graph.add_child(item)
	return item


func _mouse(point: Vector2, phase: String, delta := Vector2.ZERO) -> void:
	var event: InputEventMouse
	if phase == "motion":
		var motion := InputEventMouseMotion.new()
		motion.relative = delta
		motion.button_mask = MOUSE_BUTTON_MASK_LEFT
		event = motion
	else:
		var button := InputEventMouseButton.new()
		button.button_index = MOUSE_BUTTON_LEFT
		button.pressed = phase == "press"
		button.button_mask = MOUSE_BUTTON_MASK_LEFT if button.pressed else 0
		event = button
	event.device = 512
	event.window_id = root.get_window_id()
	event.position = root.get_final_transform() * point
	event.global_position = event.position
	Input.parse_input_event(event)
	Input.flush_buffered_events()


func _settle() -> void:
	for frame in range(4):
		await RenderingServer.frame_post_draw
		await root.get_tree().process_frame


func _capture(file: String) -> bool:
	var image := root.get_texture().get_image()
	if image == null or image.get_width() < 468 or image.get_height() < 250:
		return false
	# Compare the graph area independently of the surrounding window size.
	return image.get_region(Rect2i(0, 0, 468, 250)).save_png(output.path_join(file)) == OK


func _begin(fixture: Node, start: Vector2, target: Vector2) -> void:
	fixture.call("reset_events")
	_mouse(start, "press")
	_mouse(target, "motion", target - start)
	await _settle()


func _expect(fixture: Node, label: String, expected: PackedStringArray) -> bool:
	var actual := PackedStringArray(fixture.call("events"))
	if actual != expected:
		print("DRAG MISMATCH ", label, ": ", actual, " expected ", expected)
	return actual == expected


func run(window: Window, path: String, folder: String, before: bool) -> bool:
	root = window
	output = folder
	var script := load(path) as Script
	var fixture := script.new() as Node if script and script.can_instantiate() else null
	if not fixture:
		return false
	root.add_child(fixture)
	var graph := CallbackGraph.new()
	graph.size = Vector2(468, 250)
	graph.show_grid = false
	graph.minimap_enabled = false
	graph.show_menu = false
	root.add_child(graph)
	var source := _add_node(graph, "Source", Vector2(24, 55))
	var target := _add_node(graph, "Target", Vector2(340, 55))
	fixture.call("watch_drag", graph)
	await _settle()
	var start := source.position + source.get_output_port_position(0)
	var end := target.position + target.get_input_port_position(0)
	var connect := "connect:Source:0→Target:0"
	var start_output := "start:Source:0:true"
	var empty := [start_output, "empty:from:Source:0", "end"]

	await _begin(fixture, start, end)
	var snapped_frame := _capture("snapped.png")
	_mouse(end, "release")
	var valid := _expect(fixture, "valid", [start_output, connect, "end"])

	await _begin(fixture, end, start)
	_mouse(start, "release")
	var reverse := _expect(fixture, "reverse", ["start:Target:0:false", connect, "end"])

	await _begin(fixture, start, end)
	graph.remove_child(target)
	await _settle()
	var departed_frame := _capture("departed.png")
	_mouse(end, "release")
	var departed := _expect(fixture, "departed", [start_output, connect, "end"] if before else empty)
	print("GRAPH_DRAG_TARGET valid=", valid, " reverse=", reverse, " departed=", "stale" if before and departed else departed)
	var passed := valid and reverse and departed and snapped_frame and departed_frame
	graph.add_child(target)
	await _settle()

	if not before:
		await _begin(fixture, start, end)
		target.set_slot(0, false, 1, Color.BLUE, true, 1, Color.BLUE)
		_mouse(end, "release")
		var disabled := _expect(fixture, "disabled", empty)
		target.set_slot(0, true, 1, Color.BLUE, true, 1, Color.BLUE)
		await _settle()

		await _begin(fixture, start, end)
		graph.scroll_offset += Vector2(0, 70)
		await _settle()
		_mouse(end, "release")
		var scrolled := _expect(fixture, "scrolled", empty)
		graph.scroll_offset -= Vector2(0, 70)
		await _settle()

		await _begin(fixture, start, end)
		var off_port := end + Vector2(0, 48)
		_mouse(off_port, "release")
		var release_position := _expect(fixture, "release position", empty)

		await _begin(fixture, start, end)
		graph.on_hover = func(): target.set_slot_type_left(0, 2)
		_mouse(end, "release")
		var changed_target := not graph.on_hover.is_valid() and _expect(fixture, "callback target type", empty)
		target.set_slot_type_left(0, 1)
		await _settle()

		await _begin(fixture, start, end)
		graph.on_hover = func(): source.set_slot_type_right(0, 2)
		_mouse(end, "release")
		var changed_source := not graph.on_hover.is_valid() and _expect(fixture, "callback source type", empty)
		source.set_slot_type_right(0, 1)
		await _settle()

		target.set_slot_type_left(0, 2)
		graph.add_valid_connection_type(1, 2)
		await _begin(fixture, start, end)
		graph.on_hover = func(): graph.remove_valid_connection_type(1, 2)
		_mouse(end, "release")
		var changed_rule := not graph.on_hover.is_valid() and _expect(fixture, "callback compatibility rule", empty)
		target.set_slot_type_left(0, 1)
		await _settle()

		await _begin(fixture, end, start)
		graph.on_hover = func(): source.name = "Renamed"
		_mouse(start, "release")
		var renamed := not graph.on_hover.is_valid() and _expect(fixture, "callback reverse target rename",
			["start:Target:0:false", "empty:to:Target:0", "end"])
		source.name = "Source"
		await _settle()

		await _begin(fixture, start, end)
		_mouse(end, "release")
		var recovered := _expect(fixture, "callback recovery", [start_output, connect, "end"])

		await _begin(fixture, start, end)
		graph.remove_child(source)
		_add_node(graph, "Source", Vector2(24, 55))
		await _settle()
		_mouse(end, "release")
		var replaced := _expect(fixture, "replaced origin", [start_output, "end"])
		source.free()

		print("GRAPH_DRAG_TARGET_CHANGES disabled=", disabled, " scrolled=", scrolled,
			" release_position=", release_position, " replaced=", replaced)
		print("GRAPH_DRAG_TARGET_CALLBACK target_type=", changed_target, " source_type=", changed_source,
			" changed_rule=", changed_rule, " reverse_rename=", renamed, " recovered=", recovered)
		passed = passed and disabled and scrolled and release_position and replaced
		passed = passed and changed_target and changed_source and changed_rule and renamed and recovered

	var graph_id := graph.get_instance_id()
	graph.free()
	fixture.free()
	await root.get_tree().process_frame
	var released := not is_instance_id_valid(graph_id)
	print("GRAPH_DRAG_TARGET_RESULT passed=", passed, " released=", released)
	return passed and released
