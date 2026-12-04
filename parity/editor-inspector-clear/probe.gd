@tool
extends EditorPlugin

const SCRIPT := "@SCRIPT@"
const SCENE := "res://inspected.tscn"
const FIXTURE_META := &"inspector_clear_fixture"
var author: EditorPlugin
var active_target: Node
var visible_active := false
var edit_events: Array[String] = []

func _enter_tree() -> void:
	probe.call_deferred()

func _handles(value: Object) -> bool:
	return value is Node and value.has_meta(FIXTURE_META)

func _edit(value: Object) -> void:
	active_target = value as Node
	edit_events.push_back(str(active_target.name) if active_target != null else "-")

func _make_visible(shown: bool) -> void:
	visible_active = shown

func frames(count: int = 8) -> void:
	for frame in count:
		await get_tree().process_frame

func probe() -> void:
	await frames()
	if DisplayServer.get_name() != "headless":
		finish(false)
		return
	EditorInterface.open_scene_from_path(SCENE)
	await frames()
	var root := EditorInterface.get_edited_scene_root()
	if root == null or root.scene_file_path != SCENE:
		finish(false)
		return
	if not SCRIPT.is_empty():
		author = load(SCRIPT).new()
		if author == null:
			finish(false)
			return
		add_child(author)
	var public := EditorInterface.get_inspector()
	var local := EditorInspector.new()
	add_child(local)
	var a := root.get_node("A")
	var b := root.get_node("B")
	var c := root.get_node("C")
	for node in [a, b, c]:
		node.set_meta(FIXTURE_META, true)
	var local_events: Array[String] = []
	local.edited_object_changed.connect(func():
		var edited := local.get_edited_object() as Node
		local_events.push_back(str(edited.name) if edited != null else "-"))
	var initial := edit_events.size()
	inspect_target(a, true)
	await frames()
	var bypassed := public.get_edited_object() == a and active_target == null and edit_events.size() == initial
	inspect_target(b, false)
	await frames()
	var global := public.get_edited_object() == b and active_target == b and visible_active
	edit_target(local, c)
	await frames()
	var connected := watched(c, local)
	var isolated := local.get_edited_object() == c and public.get_edited_object() == b and active_target == b
	edit_target(local, null)
	await frames()
	edit_target(local, null)
	await frames()
	var local_clear := local.get_edited_object() == null and not watched(c, local) \
		and public.get_edited_object() == b and active_target == b and local_events == ["C", "-"]
	var live_c := is_instance_valid(c) and c.get_parent() == root
	edit_target(local, a)
	await frames()
	var independent := local.get_edited_object() == a and watched(a, local)
	inspect_target(null, false)
	await frames()
	var global_clear := public.get_edited_object() == null and not watched(b, public) and local.get_edited_object() == a and watched(a, local)
	print("INSPECTOR_GLOBAL_CLEAR target=", public.get_edited_object(), " plugin=", active_target,
		" shown=", visible_active, " previous_subscription=", watched(b, public))
	var live_b := is_instance_valid(b) and b.get_parent() == root
	inspect_target(c, false)
	await frames()
	var recovered := public.get_edited_object() == c and active_target == c and visible_active \
		and local.get_edited_object() == a
	inspect_target(null, true)
	await frames()
	var clear_requested := public.get_edited_object() == null and not watched(c, public)
	print("INSPECTOR_INSPECTOR_ONLY_CLEAR target=", public.get_edited_object(), " plugin=", active_target,
		" shown=", visible_active, " previous_subscription=", watched(c, public))
	edit_target(local, null)
	await frames()
	var scoped := local_events == ["C", "-", "A", "-"] and not watched(a, local)
	var local_id := local.get_instance_id()
	local.free()
	var released := not is_instance_id_valid(local_id)
	# Clear temporary metadata before closing the editor's actual source scene.
	for node in [a, b, c]:
		node.remove_meta(FIXTURE_META)
	var closed := EditorInterface.close_scene() == OK
	await frames()
	var scene_clean := closed and not is_instance_valid(a) and not is_instance_valid(b) and not is_instance_valid(c) \
		and active_target == null and not visible_active

	var global_trace := edit_events.slice(initial)
	EditorInterface.open_scene_from_path(SCENE)
	await frames()
	var reopened := EditorInterface.get_edited_scene_root()
	var node_trace := false
	if reopened != null and reopened.scene_file_path == SCENE:
		node_trace = await verify_edit_node(public, reopened.get_node("A"), reopened.get_node("B"), reopened)
		var reopened_id := reopened.get_instance_id()
		var reclosed := EditorInterface.close_scene() == OK
		await frames()
		node_trace = node_trace and reclosed and not is_instance_id_valid(reopened_id)
	if author != null:
		var author_id := author.get_instance_id()
		author.free()
		author = null
		released = released and not is_instance_id_valid(author_id)
	print("EDITOR_INSPECTOR_CLEAR_SHARED bypassed=", bypassed, " global=", global, " connected=", connected,
		" isolated=", isolated, " local_clear=", local_clear, " local_target_preserved=", live_c,
		" independent=", independent, " global_clear=", global_clear, " global_target_preserved=", live_b,
		" recovered=", recovered, " clear_requested=", clear_requested, " scoped=", scoped,
		" released=", released, " scene_clean=", scene_clean)
	print("INSPECTOR_EDIT_EVENTS global=", global_trace, " local=", local_events)
	finish(bypassed and global and connected and isolated and local_clear and live_c and independent and global_clear
		and live_b and recovered and clear_requested and scoped and released and scene_clean and node_trace)

func verify_edit_node(inspector: EditorInspector, first: Node, second: Node, root: Node) -> bool:
	edit_node_target(first)
	await frames()
	var selected := inspector.get_edited_object() == first and watched(first, inspector)
	edit_node_target(null)
	await frames()
	var cleared := inspector.get_edited_object() == null and not watched(first, inspector)
	edit_node_target(null)
	await frames()
	var repeat_stable := inspector.get_edited_object() == null and not watched(first, inspector)
	var first_preserved := is_instance_valid(first) and first.get_parent() == root
	edit_node_target(second)
	await frames()
	var rebound := inspector.get_edited_object() == second and watched(second, inspector)
	edit_node_target(null)
	await frames()
	var final_clear := inspector.get_edited_object() == null and not watched(second, inspector)
	print("EDITOR_INSPECTOR_CLEAR_EDIT_NODE selected=", selected, " cleared=", cleared, " repeat_stable=", repeat_stable,
		" first_preserved=", first_preserved, " rebound=", rebound, " final_clear=", final_clear)
	return selected and cleared and repeat_stable and first_preserved and rebound and final_clear

func edit_node_target(target: Node) -> void:
	if author == null:
		EditorInterface.edit_node(target)
	else:
		author.call("edit_node_target", target)

func watched(node: Node, inspector: EditorInspector) -> bool:
	for connection in node.get_signal_connection_list(&"property_list_changed"):
		if connection.callable.get_object() == inspector:
			return true
	return false

func inspect_target(target: Object, inspector_only: bool) -> void:
	if author == null:
		EditorInterface.inspect_object(target, "", inspector_only)
	else:
		author.call("inspect_target", target, inspector_only)

func edit_target(inspector: EditorInspector, target: Object) -> void:
	if author == null:
		inspector.edit(target)
	else:
		author.call("edit_target", inspector, target)

func finish(passed: bool) -> void:
	print("EDITOR_INSPECTOR_CLEAR_RESULT failures=", 0 if passed else 1)
	get_tree().quit(0 if passed else 1)
