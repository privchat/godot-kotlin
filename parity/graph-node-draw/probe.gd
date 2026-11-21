extends SceneTree

func _initialize() -> void:
	probe.call_deferred()

func frames() -> void:
	for frame in range(6):
		await process_frame

func probe() -> void:
	var graph := GraphEdit.new()
	graph.size = Vector2(500, 240)
	root.add_child(graph)
	var node := GraphNode.new()
	node.set_script(load("res://scripts/kotlin_graph_node_draw.kt"))
	if not node.has_method("kotlin_port_draw_mask"):
		graph.free()
		node.free()
		quit(1)
		return
	node.position_offset = Vector2(60, 70)
	node.size = Vector2(132, 70)
	var label := Label.new()
	label.text = "Value"
	node.add_child(label)
	node.set_slot(0, true, 3, Color.RED, true, 3, Color.BLUE)
	graph.add_child(node)
	node.queue_redraw()
	await frames()
	var sides: bool = node.call("kotlin_port_draw_mask") == 3
	node.hide()
	node.call("kotlin_reset_ports")
	node.queue_redraw()
	await frames()
	var hidden: bool = node.call("kotlin_port_draw_mask") == 0
	node.set_slot(0, false, 3, Color.RED, true, 3, Color.BLUE)
	node.show()
	node.queue_redraw()
	await frames()
	var changed: bool = node.call("kotlin_port_draw_mask") == 2
	var node_id := node.get_instance_id()
	graph.queue_free()
	await frames()
	var cleaned := not is_instance_id_valid(node_id)
	print("GRAPH_NODE_DRAW sides=", sides, " hidden=", hidden, " changed=", changed, " cleaned=", cleaned)
	quit(0 if sides and hidden and changed and cleaned else 1)
