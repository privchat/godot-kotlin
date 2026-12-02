@tool
extends EditorPlugin

const SLOT := "viewport_input_author"
const SHARED := "CSHARP_EDITOR_VIEWPORT_INPUT_SHARED"
var clicks := 0
var selected_node: Node3D

func _enter_tree() -> void:
	check_viewport.call_deferred()

func frames(count: int) -> void:
	for frame in count:
		await get_tree().process_frame

func surfaces(scope: Node) -> Array[Control]:
	var result: Array[Control] = []
	if scope.get_class() == "Node3DEditorViewport":
		for child in scope.get_children(true):
			if child is Control and child.get_parent() == scope and child.is_visible_in_tree():
				if child.get_signal_connection_list(&"gui_input").any(func(edge): return edge.callable.get_object() == scope):
					result.append(child)
	for child in scope.get_children(true):
		result.append_array(surfaces(child))
	return result

func check_viewport() -> void:
	await frames(12)
	EditorInterface.open_scene_from_path("res://sample.tscn")
	EditorInterface.set_main_screen_editor("3D")
	await frames(12)
	var found := surfaces(EditorInterface.get_base_control())
	if found.size() != 1:
		print("viewport fixture found ", found.size(), " real visible surfaces")
		get_tree().quit(1)
		return
	selected_node = EditorInterface.get_edited_scene_root() as Node3D
	if selected_node == null:
		get_tree().quit(1)
		return
	var surface := found[0]
	var native_view := surface.get_parent()
	native_view.connect(&"clicked", func(): clicks += 1)
	EditorInterface.set_plugin_enabled(SLOT, true)
	var owner := get_tree().get_first_node_in_group(&"viewport_input_author")
	if owner == null:
		get_tree().quit(1)
		return
	var passed := observe(surface, owner, 0, true)
	var stopped := observe(surface, owner, 1, false)
	var custom := observe(surface, owner, 2, true)
	var unknown := observe(surface, owner, 3, true) and observe(surface, owner, -1, true)
	var attempted_stop := observe(surface, owner, 4294967297, true)
	var attempted_custom := observe(surface, owner, 4294967298, true)
	var attempted_negative_stop := observe(surface, owner, -4294967295, true)
	var wide := attempted_stop and attempted_custom and attempted_negative_stop
	var owner_id := owner.get_instance_id()
	EditorInterface.set_plugin_enabled(SLOT, false)
	var before := clicks
	surface.gui_input.emit(test_event(false))
	var cleanup := not is_instance_id_valid(owner_id) and clicks == before + 1
	var ok := passed and stopped and custom and unknown and wide and cleanup
	print(SHARED, " pass=", passed, " stop=", stopped, " custom=", custom,
		" invalid=", unknown, " wide=", wide, " cleanup=", cleanup)
	print("CSHARP_EDITOR_VIEWPORT_INPUT_RESULT failures=", 0 if ok else 1)
	get_tree().quit(0 if ok else 1)

func observe(surface: Control, plugin: Node, mode: int, reaches_editor: bool) -> bool:
	plugin.call(&"select_input", mode)
	var selection := EditorInterface.get_selection()
	selection.clear()
	selection.add_node(selected_node)
	var before := clicks
	surface.gui_input.emit(test_event(true))
	surface.gui_input.emit(test_event(false))
	var delivered := clicks == before + 2 * int(reaches_editor)
	var left_selected := selection.get_selected_nodes().has(selected_node)
	var shape: bool = plugin.call(&"observed_input")
	print("VIEWPORT_INPUT_CASE mode=", mode, " delivered=", clicks - before, " selected=", left_selected, " shape=", shape)
	return delivered and shape and left_selected == (mode == 1 or mode == 2)

func test_event(pressed: bool) -> InputEventMouseButton:
	var event := InputEventMouseButton.new()
	event.button_index = MOUSE_BUTTON_LEFT
	event.pressed = pressed
	event.position = Vector2(53, 47)
	return event
