extends RefCounted

func _graph_port_node(node_name: String, position: Vector2, input: bool) -> GraphNode:
	var node := GraphNode.new()
	node.name = node_name
	node.position_offset = position
	node.size = Vector2(100, 70)
	var control := Label.new()
	control.text = "Value"
	node.add_child(control)
	node.set_slot(0, input, 9, Color.WHITE, not input, 9, Color.WHITE)
	return node

func _graph_port_button(viewport: SubViewport, position: Vector2, pressed: bool) -> void:
	var event := InputEventMouseButton.new()
	event.button_index = MOUSE_BUTTON_LEFT
	event.button_mask = MOUSE_BUTTON_MASK_LEFT if pressed else 0
	event.pressed = pressed
	event.position = position
	viewport.push_input(event, true)
	await viewport.get_tree().process_frame

func _graph_port_drag(viewport: SubViewport, target: Vector2) -> void:
	var event := InputEventMouseMotion.new()
	event.button_mask = MOUSE_BUTTON_MASK_LEFT
	event.position = target
	viewport.push_input(event, true)
	await viewport.get_tree().process_frame

func run(host: Node, graph_script: Script) -> bool:
	var viewport := SubViewport.new()
	viewport.size = Vector2i(560, 300)
	host.add_child(viewport)
	viewport.notify_mouse_entered()
	var graph := GraphEdit.new()
	graph.set_script(graph_script)
	graph.size = Vector2(560, 300)
	viewport.add_child(graph)
	var source := _graph_port_node("Source", Vector2(70, 90), false)
	var target := _graph_port_node("Target", Vector2(300, 90), true)
	graph.add_child(source)
	graph.add_child(target)
	for i in range(5):
		await viewport.get_tree().process_frame
	var start := source.position + source.get_output_port_position(0)
	var finish := target.position + target.get_input_port_position(0)
	graph.call("kotlin_set_port_anchors", start, finish, source.get_instance_id(), target.get_instance_id())
	graph.call("kotlin_set_hover_allowed", true)
	var connections: Array[String] = []
	graph.connection_request.connect(func(a, b, c, d): connections.append("%s:%d:%s:%d" % [a, b, c, d]))
	await _graph_port_button(viewport, start, true)
	await _graph_port_drag(viewport, finish)
	await _graph_port_button(viewport, finish, false)
	var accepted := connections == ["Source:0:Target:0"]
	graph.call("kotlin_set_hover_allowed", false)
	await _graph_port_button(viewport, start, true)
	await _graph_port_drag(viewport, finish)
	await _graph_port_button(viewport, finish, false)
	var refused := connections == ["Source:0:Target:0"]
	var callbacks := str(graph.call("kotlin_port_state")) == "input=true output=true accepted=true rejected=true"
	var graph_id := graph.get_instance_id()
	viewport.queue_free()
	await host.get_tree().process_frame
	await host.get_tree().process_frame
	var cleaned := not is_instance_id_valid(graph_id)
	print("EXTENSION_GRAPH_PORTS accepted=", accepted, " refused=", refused, " callbacks=", callbacks, " cleaned=", cleaned)
	return accepted and refused and callbacks and cleaned
