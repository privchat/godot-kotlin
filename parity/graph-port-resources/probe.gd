extends SceneTree

class LocalRelay:
	extends Node

	func clear_icons(node: GraphNode) -> void:
		node.set_slot_custom_icon_left(0, null)
		node.set_slot_custom_icon_right(0, null)

	func metadata_cycle(node: GraphNode, left_id: int, right_id: int) -> bool:
		var left: Dictionary = node.get_slot_metadata_left(0)
		var right: Resource = node.get_slot_metadata_right(0)
		node.set_slot_metadata_left(0, null)
		node.set_slot_metadata_right(0, null)
		return left.asset.get_instance_id() == left_id and left.repeat == left.asset \
			and right.get_instance_id() == right_id and left.weights == PackedFloat32Array([0.5, 2.0]) \
			and node.get_slot_metadata_left(0) == null and node.get_slot_metadata_right(0) == null

func _initialize() -> void:
	call_deferred("_run")

func _icon(width: int) -> PlaceholderTexture2D:
	var icon := PlaceholderTexture2D.new()
	icon.size = Vector2(width, 19)
	return icon

func _node(graph: GraphEdit, label_text: String, offset: Vector2) -> GraphNode:
	var node := GraphNode.new()
	node.name = StringName(label_text)
	node.title = label_text
	node.position_offset = offset
	graph.add_child(node)
	node.owner = graph
	for row_index in range(2):
		var row := Label.new()
		row.text = "Row %d" % row_index
		node.add_child(row)
		row.owner = graph
	return node

func _properties_intact(node: GraphNode) -> bool:
	return node.is_slot_enabled_left(0) and node.is_slot_enabled_right(0) \
		and node.get_slot_type_left(0) == 7 and node.get_slot_type_right(0) == 7 \
		and node.get_slot_color_left(0) == Color.RED and node.get_slot_color_right(0) == Color.BLUE \
		and not node.is_slot_draw_stylebox(0)

func _round_trip(graph: GraphEdit, extension: String) -> bool:
	var path := "user://graph-port-resources" + extension
	var packed := PackedScene.new()
	if packed.pack(graph) != OK or ResourceSaver.save(packed, path) != OK:
		return false
	var loaded := ResourceLoader.load(path, "PackedScene", ResourceLoader.CACHE_MODE_IGNORE) as PackedScene
	if loaded == null:
		DirAccess.remove_absolute(path)
		return false
	var instance := loaded.instantiate() as GraphEdit
	root.add_child(instance)
	var node := instance.get_node("Source") as GraphNode
	var sibling := node.get_slot_custom_icon_left(1)
	# Port icons and connections are stored by Godot, while port metadata is runtime state.
	var valid := _properties_intact(node) and node.get_slot_custom_icon_left(0) == null \
		and node.get_slot_custom_icon_right(0) == null and sibling != null and sibling.get_size().x == 56.0 \
		and node.get_slot_metadata_left(0) == null and node.get_slot_metadata_right(0) == null \
		and instance.is_node_connected(&"Source", 0, &"Target", 0)
	instance.free()
	DirAccess.remove_absolute(path)
	return valid

func _settle(relay: Node) -> void:
	if relay.has_method("settle_managed_references"):
		relay.call("settle_managed_references")

func _run() -> void:
	var relay: Node
	if "--stock" in OS.get_cmdline_user_args():
		relay = LocalRelay.new()
	else:
		var script := load("res://scripts/kotlin_graph_port_resources.kt")
		if script == null or not script.can_instantiate():
			quit(1)
			return
		relay = script.new()
	root.add_child(relay)
	var graph := GraphEdit.new()
	root.add_child(graph)
	var source := _node(graph, "Source", Vector2(20, 40))
	var target := _node(graph, "Target", Vector2(280, 40))
	var left := _icon(32)
	var right := _icon(42)
	var sibling := _icon(56)
	var left_asset := _icon(64)
	var right_asset := _icon(72)
	var ids := [left.get_instance_id(), right.get_instance_id(), left_asset.get_instance_id(), right_asset.get_instance_id()]
	var sibling_id := sibling.get_instance_id()
	source.set_slot(0, true, 7, Color.RED, true, 7, Color.BLUE, left, right, false)
	source.set_slot(1, true, 11, Color.GREEN, false, 11, Color.WHITE, sibling)
	target.set_slot(0, true, 7, Color.RED, false, 7, Color.BLUE)
	var edge := graph.connect_node(&"Source", 0, &"Target", 0) == OK
	source.set_slot_metadata_left(0, {"asset": left_asset, "repeat": left_asset, "weights": PackedFloat32Array([0.5, 2.0])})
	source.set_slot_metadata_right(0, right_asset)
	source.set_slot_metadata_left(1, "other-port")
	var changes: Array[int] = []
	source.slot_updated.connect(func(index: int) -> void: changes.append(index))
	var negative := true
	if relay.has_method("reject_invalid"):
		negative = relay.call("reject_invalid", source) and changes.is_empty() \
			and source.get_slot_custom_icon_left(0) == left and source.get_slot_custom_icon_right(0) == right
		print("GRAPH_PORT_RESOURCES_NATIVE rejected=", negative)
	left = null
	right = null
	left_asset = null
	right_asset = null
	relay.call("clear_icons", source)
	var metadata: bool = relay.call("metadata_cycle", source, ids[2], ids[3])
	var icons: bool = source.get_slot_custom_icon_left(0) == null and source.get_slot_custom_icon_right(0) == null \
		and source.get_slot_custom_icon_left(1) == sibling and changes == [0, 0] \
		and source.get_slot_metadata_left(1) == "other-port"
	var state := _properties_intact(source) and edge and graph.is_node_connected(&"Source", 0, &"Target", 0)
	_settle(relay)
	var released := ids.all(func(id: int) -> bool: return not is_instance_id_valid(id))
	var text := _round_trip(graph, ".tscn")
	var binary := _round_trip(graph, ".scn")
	sibling = null
	graph.free()
	_settle(relay)
	released = released and not is_instance_id_valid(sibling_id)
	relay.free()
	print("GRAPH_PORT_RESOURCES icons=", icons, " metadata=", metadata, " state=", state,
		" text=", text, " binary=", binary, " released=", released)
	var ok: bool = negative and icons and metadata and state and text and binary and released
	print("GRAPH_PORT_RESOURCES_RESULT failures=", 0 if ok else 1)
	quit(0 if ok else 1)
