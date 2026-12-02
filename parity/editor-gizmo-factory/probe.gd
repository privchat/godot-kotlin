@tool
extends EditorPlugin

const SCRIPT := "@SCRIPT@"
const SCENE := "res://gizmo_factory.tscn"
const NEGATIVE := [&"Wrong", &"Canceled", &"Abandoned", &"Replay"]
var factory: EditorNode3DGizmoPlugin

func _enter_tree() -> void:
	var script := load(SCRIPT) as Script
	if script != null and script.can_instantiate() and script.is_tool():
		factory = EditorNode3DGizmoPlugin.new()
		factory.set_script(script)
		add_node_3d_gizmo_plugin(factory)
	run.call_deferred()

func _exit_tree() -> void:
	unregister()

func unregister() -> void:
	if factory != null:
		remove_node_3d_gizmo_plugin(factory)
		if factory.has_method(&"dispose_on_main_thread"):
			factory.call(&"dispose_on_main_thread")
		factory = null

func frames(count: int = 6) -> void:
	for frame in range(count):
		await get_tree().process_frame

func run() -> void:
	var filesystem := EditorInterface.get_resource_filesystem()
	await frames()
	if filesystem.is_scanning():
		await filesystem.filesystem_changed
	if factory == null:
		result(false)
		return
	var late: bool = factory.call(&"out_of_scope")
	var root := await open_scene()
	if root == null:
		result(false)
		return
	var targets: Array[Node3D] = []
	for label in NEGATIVE + [&"ValidA", &"ValidB"]:
		var node := spawn(root, label)
		await frames()
		if label not in NEGATIVE:
			targets.append(node)
	var setup: bool = factory.call(&"setup_before_attach") and factory.call(&"factory_calls") >= 6
	var refused: bool = factory.call(&"preparation_refused")
	for label in NEGATIVE:
		refused = refused and current_gizmo(root.get_node(NodePath(label))) == null
	var first := observation(targets[0])
	var second := observation(targets[1])
	var attached: bool = not first.is_empty() and not second.is_empty() and first.id != second.id
	targets[0].scale = Vector3(2.5, 2.5, 2.5)
	targets[0].update_gizmos()
	await frames()
	var fresh := observation(targets[0])
	var redraw: bool = attached and not fresh.is_empty() and fresh.id == first.id \
		and fresh.draws > first.draws and fresh.scale == 2.5 and observation(targets[1]) == second
	var first_scene_ids: Array[int] = [first.get("id", 0), second.get("id", 0)]
	var factory_id := factory.get_instance_id()
	var close := EditorInterface.close_scene()
	await frames()
	var closed: bool = close == OK and not is_instance_valid(root) and is_instance_id_valid(factory_id) \
		and await released(first_scene_ids)
	root = await open_scene()
	if root == null:
		result(false)
		return
	var reopened := spawn(root, &"ValidA")
	await frames()
	var reopened_gizmo := observation(reopened)
	var reopened_id: int = reopened_gizmo.get("id", 0)
	var reattached := reopened_id != 0 and reopened_id not in first_scene_ids
	unregister()
	var unloaded := await released([reopened_id, factory_id])
	await frames()
	reopened.update_gizmos()
	await frames()
	var cleanup := unloaded and current_gizmo(reopened) == null
	print("CSHARP_EDITOR_GIZMO_FACTORY_SHARED scoped=", late, " setup=", setup, " attached=", attached,
		" refused=", refused, " redraw=", redraw, " scene_closed=", closed, " reopened=", reattached, " cleanup=", cleanup)
	result(late and setup and attached and refused and redraw and closed and reattached and cleanup)

func result(passed: bool) -> void:
	print("CSHARP_EDITOR_GIZMO_FACTORY_RESULT failures=", 0 if passed else 1)
	get_tree().quit(0 if passed else 1)

func open_scene() -> Node3D:
	EditorInterface.open_scene_from_path(SCENE)
	for tick in range(100):
		await get_tree().process_frame
		var root := EditorInterface.get_edited_scene_root() as Node3D
		if root != null and root.scene_file_path == SCENE:
			EditorInterface.set_main_screen_editor("3D")
			await frames()
			return root
	return null

func spawn(root: Node3D, label: StringName) -> Node3D:
	var node := Node3D.new()
	node.name = label
	root.add_child(node)
	node.owner = root
	return node

func current_gizmo(node: Node3D) -> EditorNode3DGizmo:
	for gizmo in node.get_gizmos():
		if gizmo.has_method(&"observed_scale"):
			return gizmo
	return null

func observation(node: Node3D) -> Dictionary:
	var gizmo := current_gizmo(node)
	if gizmo == null or gizmo.get_node_3d() != node or gizmo.get_plugin() != factory:
		return {}
	return {"id": gizmo.get_instance_id(), "scale": gizmo.call(&"observed_scale"), "draws": gizmo.call(&"redraw_count")}

func released(ids: Array[int]) -> bool:
	for tick in range(20):
		if ids.all(func(id: int) -> bool: return id != 0 and not is_instance_id_valid(id)):
			return true
		if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
			var collector := Node.new()
			collector.set_script(load("res://scripts/BuildProfileLifetime.cs"))
			collector.call("CollectWrappers")
			collector.free()
		await get_tree().process_frame
	return false
