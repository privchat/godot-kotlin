@tool
extends EditorPlugin

const SCRIPT := "@SCRIPT@"
const SCENE := "res://menu_scene.tscn"
const LABEL := "Mark selected nodes"
var subject: EditorContextMenuPlugin

func _enter_tree() -> void:
	var script := load(SCRIPT) as Script
	if script != null and script.can_instantiate() and script.is_tool():
		subject = EditorContextMenuPlugin.new()
		subject.set_script(script)
		add_context_menu_plugin(EditorContextMenuPlugin.CONTEXT_SLOT_SCENE_TREE, subject)
	run.call_deferred()

func _exit_tree() -> void:
	unregister()

func unregister() -> void:
	if subject != null:
		remove_context_menu_plugin(subject)
		subject = null

func frames(count: int = 6) -> void:
	for frame in range(count):
		await get_tree().process_frame

func run() -> void:
	await frames()
	var files := EditorInterface.get_resource_filesystem()
	if files.is_scanning():
		await files.filesystem_changed
	EditorInterface.open_scene_from_path(SCENE)
	await frames()
	var root := EditorInterface.get_edited_scene_root()
	var dock: Node = EditorInterface.get_base_control().find_child("Scene", true, false)
	if dock == null or not dock.is_class("SceneTreeDock"):
		var docks := EditorInterface.get_base_control().find_children("*", "SceneTreeDock", true, false)
		dock = docks[0] if docks.size() == 1 else null
	var tree: Node = dock.find_children("*", "SceneTreeEditor", true, false).front() if dock != null else null
	if subject == null or tree == null or root == null or root.scene_file_path != SCENE:
		result(false)
		return
	var alpha := root.get_node("Alpha")
	var child := alpha.get_node("Child")
	var zulu := root.get_node("Zulu")
	var spare := root.get_node("Spare")
	select([])
	await frames()
	var popup := await menu(dock, tree)
	var empty: bool = popup != null and option(popup) < 0 and subject.call(&"listed_selection") == ""
	if popup != null:
		popup.hide()
	select([alpha, child, zulu])
	await frames()
	popup = await menu(dock, tree)
	var id := option(popup)
	var listed: bool = id >= 0 and subject.call(&"listed_selection") == "Alpha,Zulu"
	if popup != null:
		popup.hide()
	var canceled: bool = listed and subject.call(&"activation_count") == 0 and alpha.name == &"Alpha" and zulu.name == &"Zulu"
	await frames()
	popup = await menu(dock, tree)
	id = option(popup)
	select([spare])
	await frames()
	if id >= 0:
		popup.id_pressed.emit(id)
	if popup != null:
		popup.hide()
	print("SCENE_MENU_ORIGINAL id=", id, " calls=", subject.call(&"activation_count"), " list=", subject.call(&"listed_selection"), " action=", subject.call(&"activated_selection"), " names=", [alpha.name, child.name, zulu.name, spare.name])
	var original: bool = id >= 0 and subject.call(&"activation_count") == 1 \
		and subject.call(&"activated_selection") == "Alpha,Zulu" and alpha.name == &"Alpha_Marked" \
		and zulu.name == &"Zulu_Marked" and child.name == &"Child" and spare.name == &"Spare"
	select([alpha, zulu])
	popup = await menu(dock, tree)
	id = option(popup)
	var stale_listing: bool = subject.call(&"listed_selection") == "Alpha_Marked,Zulu_Marked"
	zulu.free()
	if id >= 0:
		popup.id_pressed.emit(id)
	if popup != null:
		popup.hide()
	print("SCENE_MENU_STALE id=", id, " calls=", subject.call(&"activation_count"), " saved=", subject.call(&"saved_context_stale"), " action=", subject.call(&"activated_selection"), " name=", alpha.name)
	var stale: bool = id >= 0 and stale_listing and subject.call(&"saved_context_stale") \
		and subject.call(&"activation_count") == 1 and alpha.name == &"Alpha_Marked"
	select([alpha])
	popup = await menu(dock, tree)
	id = option(popup)
	if id >= 0:
		popup.id_pressed.emit(id)
	if popup != null:
		popup.hide()
	print("SCENE_MENU_RECOVERED id=", id, " calls=", subject.call(&"activation_count"), " list=", subject.call(&"listed_selection"), " action=", subject.call(&"activated_selection"), " selection=", selected_names(), " name=", alpha.name)
	var recovered: bool = id >= 0 and subject.call(&"activated_selection") == "Alpha_Marked" \
		and subject.call(&"activation_count") == 2 and alpha.name == &"Alpha_Marked_Marked"
	var lifetime := weakref(subject)
	unregister()
	await frames()
	popup = await menu(dock, tree)
	var removed := popup != null and option(popup) < 0
	if popup != null:
		popup.hide()
	var freed := await released(lifetime)
	print("SCENE_MENU_REMOVED item=", removed, " freed=", freed)
	var cleanup: bool = removed and freed
	print("CSHARP_EDITOR_SCENE_TREE_MENU_SHARED empty=", empty, " listed=", listed, " canceled=", canceled,
		" original=", original, " stale=", stale, " recovered=", recovered, " cleanup=", cleanup)
	result(empty and listed and canceled and original and stale and recovered and cleanup)

func result(passed: bool) -> void:
	print("CSHARP_EDITOR_SCENE_TREE_MENU_RESULT failures=", 0 if passed else 1)
	get_tree().quit(0 if passed else 1)

func selected_names() -> Array:
	return EditorInterface.get_selection().get_selected_nodes().map(func(node: Node): return node.name)

func select(nodes: Array[Node]) -> void:
	var selection := EditorInterface.get_selection()
	selection.clear()
	for node in nodes:
		selection.add_node(node)

func menu(dock: Node, tree: Node) -> PopupMenu:
	tree.emit_signal(&"rmb_pressed", Vector2.ZERO)
	await frames(2)
	for popup in dock.get_children(true):
		if popup is PopupMenu and popup.item_count > 0:
			return popup
	return null

func option(popup: PopupMenu) -> int:
	if popup != null:
		for index in range(popup.item_count):
			if popup.get_item_text(index) == LABEL:
				return popup.get_item_id(index)
	return -1

func released(reference: WeakRef) -> bool:
	for tick in range(20):
		if reference.get_ref() == null:
			return true
		if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
			var collector := Node.new()
			collector.set_script(load("res://scripts/BuildProfileLifetime.cs"))
			collector.call("CollectWrappers")
			collector.free()
		await get_tree().process_frame
	return reference.get_ref() == null
