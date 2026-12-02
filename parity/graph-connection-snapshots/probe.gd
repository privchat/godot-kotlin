extends SceneTree

const SCRIPT := "res://scripts/kotlin_graph_connection_snapshots.kt"
const FIRST := "输出:0→接收:0:true"
const SECOND := "输出:0→备选:0:false"
const SWITCHED := "输出:0→备选:0:true"


func _initialize() -> void:
	run.call_deferred()


func frames(count: int = 6) -> void:
	for step in count:
		await process_frame


func graph_node(name_text: String, offset: Vector2, parent: Node, owner_node: Node,
		left: bool = true, left_type: int = 3) -> GraphNode:
	var node := GraphNode.new()
	node.name = name_text
	node.position_offset = offset
	node.size = Vector2(130, 75)
	var label := Label.new()
	label.text = name_text
	node.add_child(label)
	node.set_slot(0, left, left_type, Color.WHITE, true, 3, Color.WHITE)
	parent.add_child(node)
	node.owner = owner_node
	label.owner = owner_node
	return node


func make_graph() -> GraphEdit:
	var graph := GraphEdit.new()
	graph.size = Vector2(680, 510)
	root.add_child(graph)
	graph_node("输出", Vector2(45, 60), graph, graph)
	graph_node("接收", Vector2(340, 60), graph, graph)
	graph_node("备选", Vector2(340, 260), graph, graph)
	graph_node("异型", Vector2(480, 300), graph, graph, true, 9)
	graph_node("Disabled", Vector2(520, 150), graph, graph, false)
	var plain := Node.new()
	plain.name = "Plain"
	graph.add_child(plain)
	plain.owner = graph
	graph_node("Nested", Vector2.ZERO, plain, graph)
	return graph


func row_metadata(value: Dictionary) -> bool:
	return value.size() == 5 and value.keys().all(func(key): return typeof(key) == TYPE_STRING) \
		and typeof(value.from_node) == TYPE_STRING_NAME and typeof(value.to_node) == TYPE_STRING_NAME \
		and typeof(value.from_port) == TYPE_INT and typeof(value.to_port) == TYPE_INT \
		and typeof(value.keep_alive) == TYPE_BOOL


func point_for(graph: GraphEdit, target: NodePath) -> Vector2:
	var a := graph.get_node(^"输出") as GraphNode
	var b := graph.get_node(target) as GraphNode
	return (a.position + a.get_output_port_position(0) + b.position + b.get_input_port_position(0)) * 0.5


func keep_sources(actor: Resource, graph: GraphEdit) -> Dictionary:
	var id := graph.get_instance_id()
	var hit := point_for(graph, ^"接收")
	var box := Rect2(hit - Vector2(12, 12), Vector2(24, 24))
	var raw := graph.get_connection_list()
	var from := graph.get_connection_list_from_node(&"接收")
	var area := graph.get_connections_intersecting_with_rect(box)
	var closest := graph.get_closest_connection_at_point(hit, 8)
	var meta: bool = raw.get_typed_builtin() == TYPE_DICTIONARY and from.get_typed_builtin() == TYPE_DICTIONARY \
		and area.get_typed_builtin() == TYPE_DICTIONARY and raw.size() == 2 and raw.all(row_metadata) \
		and from.size() == 1 and row_metadata(from[0]) and area.size() == 1 and row_metadata(area[0]) \
		and row_metadata(closest)
	var all_edges: bool = actor.call("all_rows", id) == [FIRST, SECOND] and actor.call("legacy_rows", id) == true
	var incident: bool = actor.call("incident_rows", id, &"输出") == [FIRST, SECOND] \
		and actor.call("incident_rows", id, &"接收") == [FIRST] \
		and actor.call("incident_rows", id, &"Missing").is_empty()
	var point: bool = actor.call("nearest", id, hit, 8.0) == FIRST \
		and actor.call("nearest", id, Vector2(650, 420), 4.0) == "" \
		and actor.call("nearest", id, Vector2(INF, 0), 4.0) == "rejected" \
		and actor.call("nearest", id, hit, -1.0) == "rejected" \
		and actor.call("nearest", id, hit, 1e100) == "rejected"
	var rect: bool = actor.call("capture_rect", id, Rect2(hit, Vector2.ZERO)) == true \
		and actor.call("saved_rows").is_empty() and actor.call("capture_rect", id, box) == true \
		and actor.call("saved_rows") == [FIRST] \
		and actor.call("capture_rect", id, Rect2(hit, Vector2(-2, 10))) == false \
		and actor.call("capture_rect", id, Rect2(hit, Vector2(INF, 10))) == false \
		and actor.call("saved_rows") == [FIRST]
	return {"metadata": meta, "all": all_edges, "incident": incident, "point": point, "rect": rect}


func verify_atomic(actor: Resource, graph: GraphEdit) -> Dictionary:
	var id := graph.get_instance_id()
	var refused := true
	for invalid in ["wrong_type", "missing", "plain_node", "nested", "disabled", "invalid_port",
			"negative_port", "wrong_width", "duplicate", "budget"]:
		var failure: bool = actor.call("replace_case", id, invalid) == false
		refused = failure and actor.call("all_rows", id) == [FIRST, SECOND] and refused
	var worker := Thread.new()
	var threaded := worker.start(func(): return actor.call("replace_case", id, "switch")) == OK
	if threaded:
		threaded = worker.wait_to_finish() == false and actor.call("all_rows", id) == [FIRST, SECOND]
	graph.add_valid_connection_type(9, 3)
	refused = actor.call("replace_case", id, "wrong_type") == false \
		and actor.call("all_rows", id) == [FIRST, SECOND] and refused
	graph.remove_valid_connection_type(9, 3)
	graph.add_valid_connection_type(3, 9)
	var compatible: bool = actor.call("replace_case", id, "wrong_type") == true \
		and actor.call("all_rows", id) == [SWITCHED, "输出:0→异型:0:true"]
	graph.remove_valid_connection_type(3, 9)
	return {"invalid": refused, "threaded": threaded, "compatible": compatible}


func undo_redo(actor: Resource, graph_id: int) -> bool:
	var history := UndoRedo.new()
	history.create_action("Replace selected graph connections")
	history.add_do_method(Callable(actor, "replace_case").bind(graph_id, "switch"))
	history.add_undo_method(Callable(actor, "replace_case").bind(graph_id, "captured"))
	history.commit_action()
	var changed: bool = actor.call("all_rows", graph_id) == [SWITCHED]
	var undone: bool = history.undo() and actor.call("all_rows", graph_id) == [FIRST]
	var redone: bool = history.redo() and actor.call("all_rows", graph_id) == [SWITCHED]
	var restored: bool = history.undo() and actor.call("all_rows", graph_id) == [FIRST]
	var history_id := history.get_instance_id()
	history.free()
	return changed and undone and redone and restored and not is_instance_id_valid(history_id)


func saved_roundtrip(actor: Resource, graph: GraphEdit, extension: String) -> bool:
	var packed := PackedScene.new()
	var path: String = get_script().resource_path.get_base_dir().path_join("graph_connection_snapshots." + extension)
	if packed.pack(graph) != OK or ResourceSaver.save(packed, path) != OK:
		return false
	var loaded := ResourceLoader.load(path, "PackedScene", ResourceLoader.CACHE_MODE_IGNORE) as PackedScene
	DirAccess.remove_absolute(path)
	if loaded == null:
		return false
	var replay := loaded.instantiate() as GraphEdit
	root.add_child(replay)
	await frames()
	var id := replay.get_instance_id()
	var stable: bool = actor.call("all_rows", id) == [FIRST] and actor.call("legacy_rows", id) == true \
		and actor.call("nearest", id, point_for(replay, ^"接收"), 8.0) == FIRST
	replay.free()
	return stable and not is_instance_id_valid(id)


func release_actor(reference: WeakRef) -> bool:
	for attempt in range(6):
		if reference.get_ref() == null:
			return true
		if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
			var node := Node.new()
			node.set_script(load("res://scripts/BuildProfileLifetime.cs"))
			node.call("CollectWrappers")
			node.free()
		await process_frame
	return reference.get_ref() == null


func run() -> void:
	var script := load(SCRIPT) as Script
	var actor := script.new() as Resource if script and script.can_instantiate() else null
	if actor == null:
		print("GRAPH_CONNECTION_SNAPSHOTS_RESULT failures=1")
		quit(1)
		return
	var graph := make_graph()
	graph.connect_node(&"输出", 0, &"接收", 0, true)
	graph.connect_node(&"输出", 0, &"备选", 0, false)
	await frames()
	var captured := keep_sources(actor, graph)
	var refused := verify_atomic(actor, graph)
	var source_id := graph.get_instance_id()
	graph.free()
	var detached: bool = not is_instance_id_valid(source_id) \
		and actor.call("replace_case", source_id, "switch") == false and actor.call("saved_rows") == [FIRST]
	var target := make_graph()
	var id := target.get_instance_id()
	var applied: bool = actor.call("replace_case", id, "captured") == true and actor.call("all_rows", id) == [FIRST]
	await frames()
	applied = applied and actor.call("nearest", id, point_for(target, ^"接收"), 8.0) == FIRST
	var history := undo_redo(actor, id)
	var text := await saved_roundtrip(actor, target, "tscn")
	var binary := await saved_roundtrip(actor, target, "scn")
	var cleared: bool = actor.call("replace_case", id, "clear") == true and actor.call("all_rows", id).is_empty()
	target.free()
	var reference: WeakRef = weakref(actor)
	actor = null
	var cleanup := await release_actor(reference) and not is_instance_id_valid(id)
	var passed: bool = captured.values().all(func(x): return x) and refused.values().all(func(x): return x) \
		and detached and applied and history and text and binary and cleared and cleanup
	print("GRAPH_CONNECTION_SNAPSHOTS_SHARED metadata=", captured.metadata, " all=", captured.all,
		" incident=", captured.incident, " point=", captured.point, " rect=", captured.rect,
		" invalid=", refused.invalid, " threaded=", refused.threaded, " compatible=", refused.compatible,
		" detached=", detached, " applied=", applied, " undo_redo=", history, " text=", text, " binary=", binary,
		" cleared=", cleared, " cleanup=", cleanup)
	print("GRAPH_CONNECTION_SNAPSHOTS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
