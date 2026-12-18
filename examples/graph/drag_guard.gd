extends Node
## Attach as a direct child before any drag. Cancel on graph topology changes.
var graph: GraphEdit
var active := false


func _enter_tree() -> void:
	graph = get_parent() as GraphEdit
	if not graph:
		return
	graph.connection_drag_started.connect(_started)
	graph.connection_drag_ended.connect(_ended)
	graph.child_entered_tree.connect(_watch)
	graph.child_exiting_tree.connect(_forget)
	for child in graph.get_children():
		_watch(child)


func _exit_tree() -> void:
	if not graph:
		return
	cancel_before_edit()
	graph.child_entered_tree.disconnect(_watch)
	graph.child_exiting_tree.disconnect(_forget)
	for child in graph.get_children():
		_disconnect_slot(child)
	graph.connection_drag_started.disconnect(_started)
	graph.connection_drag_ended.disconnect(_ended)
	active = false
	graph = null


func _watch(child: Node) -> void:
	if child is GraphNode and not child.slot_updated.is_connected(_slot_changed):
		child.slot_updated.connect(_slot_changed)


func _disconnect_slot(child: Node) -> void:
	if child is GraphNode and child.slot_updated.is_connected(_slot_changed):
		child.slot_updated.disconnect(_slot_changed)


func _forget(child: Node) -> void:
	if child is GraphNode:
		_disconnect_slot(child)
		cancel_before_edit()


func _slot_changed(_slot: int) -> void:
	cancel_before_edit()


func _started(_id: StringName, _port: int, _output: bool) -> void:
	active = true


func _ended() -> void:
	active = false


func cancel_before_edit() -> void:
	if active:
		active = false
		graph.force_connection_drag_end()
