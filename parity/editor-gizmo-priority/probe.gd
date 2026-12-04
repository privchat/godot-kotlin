@tool
extends EditorPlugin

const SCRIPT := "@SCRIPT@"
const SCENE := "res://gizmo_priority.tscn"
const EXPECTED := ["Maximum", "High", "Lower overflow", "Upper overflow", "Low", "Minimum"]
var plugins: Array[EditorNode3DGizmoPlugin] = []

func _enter_tree() -> void:
	run.call_deferred()

func _exit_tree() -> void:
	unregister()

func unregister() -> void:
	while not plugins.is_empty():
		var plugin: EditorNode3DGizmoPlugin = plugins.pop_back()
		remove_node_3d_gizmo_plugin(plugin)

func frames(count: int = 6) -> void:
	for frame in range(count):
		await get_tree().process_frame

func add_priority(script: Script, plugin_name: String, priority: int) -> void:
	var plugin := EditorNode3DGizmoPlugin.new()
	plugin.set_script(script)
	plugin.call(&"set_test_priority", plugin_name, priority)
	plugins.append(plugin)
	add_node_3d_gizmo_plugin(plugin)

func names(node: Node3D) -> Array[String]:
	var result: Array[String] = []
	for gizmo in node.get_gizmos():
		if gizmo.has_method(&"observed_scale"):
			result.append(gizmo.get_plugin().call(&"_get_gizmo_name"))
	return result

func gizmo_ids(node: Node3D) -> Array[int]:
	var result: Array[int] = []
	for gizmo in node.get_gizmos():
		if gizmo.has_method(&"observed_scale"):
			result.append(gizmo.get_instance_id())
	return result

func plugin_ids() -> Array[int]:
	var result: Array[int] = []
	for plugin in plugins:
		result.append(plugin.get_instance_id())
	return result

func released(ids: Array[int]) -> bool:
	for frame in range(20):
		if ids.all(func(id: int) -> bool: return not is_instance_id_valid(id)):
			return true
		await get_tree().process_frame
	return false

func run() -> void:
	await frames()
	var fs := EditorInterface.get_resource_filesystem()
	if fs.is_scanning():
		await fs.filesystem_changed
	var script := load(SCRIPT) as Script
	if script == null or not script.can_instantiate() or not script.is_tool():
		get_tree().quit(1)
		return
	add_priority(script, "Upper overflow", 4294967317)
	add_priority(script, "Low", -20)
	add_priority(script, "Maximum", 2147483647)
	add_priority(script, "Minimum", -2147483648)
	add_priority(script, "Lower overflow", -4294967317)
	add_priority(script, "High", 20)
	EditorInterface.open_scene_from_path(SCENE)
	var root: Node3D
	for tick in range(100):
		await get_tree().process_frame
		root = EditorInterface.get_edited_scene_root() as Node3D
		if root != null and root.scene_file_path == SCENE:
			break
	if root == null or root.scene_file_path != SCENE:
		get_tree().quit(1)
		return
	EditorInterface.set_main_screen_editor("3D")
	await frames()
	var target := Node3D.new()
	target.name = &"PriorityTarget"
	root.add_child(target)
	target.owner = root
	await frames()
	var ordered := names(target)
	var ids := gizmo_ids(target) + plugin_ids()
	unregister()
	var closed := EditorInterface.close_scene() == OK
	await frames()
	var cleanup := closed and not is_instance_valid(target) and await released(ids)
	print("EDITOR_GIZMO_PRIORITY order=", "|".join(ordered), " cleanup=", cleanup)
	var passed := ordered == EXPECTED and ids.size() == 12 and cleanup
	print("EDITOR_GIZMO_PRIORITY_RESULT failures=", 0 if passed else 1)
	get_tree().quit(0 if passed else 1)
