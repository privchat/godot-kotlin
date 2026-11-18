@tool
extends EditorPlugin

const NODE_NAME := &"CaptionProbe"
const BASIC_TITLE := "Preview 初"
const UPDATED_TITLE := "Blend 终 Ω"
const COLLECTOR := "res://scripts/MixerPostProcessGc.cs"

var failures := 0

func _enter_tree() -> void:
	_run.call_deferred()

func _frames(count: int) -> void:
	for frame in count:
		await get_tree().process_frame

func _graph_nodes() -> Array[GraphNode]:
	var matches: Array[GraphNode] = []
	for node in EditorInterface.get_base_control().find_children("*", "GraphNode", true, false):
		if node.get_meta(&"_animation_node_name", &"") == NODE_NAME:
			matches.append(node)
	return matches

func _title_matches(expected: String) -> bool:
	for frame in 60:
		var matches := _graph_nodes()
		if matches.size() == 1 and matches[0].title == expected:
			return true
		await get_tree().process_frame
	return false

func _run() -> void:
	await _frames(16)
	EditorInterface.open_scene_from_path("res://caption.tscn")
	await _frames(8)
	var scene := EditorInterface.get_edited_scene_root()
	var tree := scene.get_node_or_null("Rig") as AnimationTree if scene != null else null
	var alternate := scene.get_node_or_null("Alternate") as AnimationTree if scene != null else null
	var script := load("@SCRIPT@") as Script
	if tree == null or alternate == null or script == null or not script.is_tool():
		print("CSHARP_ANIMATIONCAPTION_FAIL missing AnimationTree or tool script")
		get_tree().quit(1)
		return
	var blend := AnimationNodeBlendTree.new()
	var node := AnimationNodeExtension.new()
	blend.add_node(NODE_NAME, node, Vector2.ZERO)
	tree.tree_root = blend
	EditorInterface.edit_node(tree)
	await _frames(8)

	for round in 2:
		node.set_script(script)
		node.emit_changed()
		var initial := await _title_matches(BASIC_TITLE)
		var calls := int(node.call("kotlin_caption_calls"))
		node.call("kotlin_set_caption", UPDATED_TITLE)
		var updated := await _title_matches(UPDATED_TITLE)
		var callback := calls > 0 and int(node.call("kotlin_caption_calls")) > calls
		node.set_script(null)
		node.emit_changed()
		var fallback := await _title_matches("Node")
		if not (initial and updated and callback and fallback):
			failures += 1
		print("CSHARP_ANIMATIONCAPTION_ROUND round=", round, " initial=", initial, " updated=", updated,
			" callbacks=", callback, " fallback=", fallback)

	alternate.tree_root = AnimationNodeBlendTree.new()
	EditorInterface.edit_node(alternate)
	await _frames(8)
	var graph_replaced := _graph_nodes().is_empty()
	blend.remove_node(NODE_NAME)
	tree.tree_root = null
	blend = null
	var released := weakref(node)
	node = null
	await _frames(4)
	if released.get_ref() != null and ResourceLoader.exists(COLLECTOR):
		var collector: RefCounted = load(COLLECTOR).new()
		collector.call("collect_wrappers")
		collector = null
		await _frames(2)
	var cleaned := released.get_ref() == null
	if not cleaned or not graph_replaced:
		failures += 1
	print("CSHARP_ANIMATIONCAPTION_RELEASE resource=", cleaned, " graph_replaced=", graph_replaced)
	print("CSHARP_ANIMATIONCAPTION_RESULT failures=", failures)
	get_tree().quit(failures)
