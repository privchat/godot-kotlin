@tool
extends EditorPlugin

const SCRIPT := "@SCRIPT@"
const LABEL := "Inspect editor path"
const DOC := "res://folder/example.gd"
const SLOTS := [EditorContextMenuPlugin.CONTEXT_SLOT_SCENE_TABS, EditorContextMenuPlugin.CONTEXT_SLOT_SCRIPT_EDITOR,
	EditorContextMenuPlugin.CONTEXT_SLOT_FILESYSTEM_CREATE]
var plugins: Array[EditorContextMenuPlugin] = []

func _enter_tree() -> void:
	var script := load(SCRIPT) as Script
	if script != null and script.can_instantiate() and script.is_tool():
		for slot in SLOTS:
			var subject := EditorContextMenuPlugin.new()
			subject.set_script(script)
			add_context_menu_plugin(slot, subject)
			plugins.append(subject)
	run.call_deferred()

func _exit_tree() -> void:
	unregister()

func unregister() -> void:
	for subject in plugins:
		remove_context_menu_plugin(subject)
	plugins.clear()

func run() -> void:
	await frames(12)
	if plugins.size() != 3:
		result(false)
		return
	EditorInterface.open_scene_from_path("res://first.tscn")
	await frames(6)
	EditorInterface.open_scene_from_path("res://second.tscn")
	await frames(6)
	var base := EditorInterface.get_base_control()
	var scene_tabs := one(base, "EditorSceneTabs")
	var tabs := one(scene_tabs, "TabBar") as TabBar
	if tabs == null:
		result(false)
		return
	var first := -1
	for index in range(tabs.tab_count):
		if tabs.get_tab_title(index).begins_with("first"):
			first = index
	if first < 0:
		print("PATH_MENU_SCENE no matching tab count=", tabs.tab_count)
		result(false)
		return
	# Expose both tabs to the native hit test in the headless layout.
	tabs.clip_tabs = false
	tabs.ensure_tab_visible(first)
	var first_point := tabs.get_tab_rect(first).get_center()
	if tabs.get_tab_idx_at_point(first_point) != first:
		result(false)
		return
	press_tab_menu(tabs, first_point)
	var scene := accepted(scene_tabs, 0, "scene:res://first.tscn", 1) \
		and EditorInterface.get_edited_scene_root().scene_file_path == "res://second.tscn"
	var current_tab := tabs.current_tab
	tabs.ensure_tab_visible(current_tab)
	var active_point := tabs.get_tab_rect(current_tab).get_center()
	var hit_active := tabs.get_tab_idx_at_point(active_point) == current_tab
	press_tab_menu(tabs, active_point)
	var active_scene := accepted(scene_tabs, 0, "scene:res://second.tscn", 2) and hit_active
	press_tab_menu(tabs, Vector2(-100, -100))
	var empty_scene := accepted(scene_tabs, 0, "scene:", 3)
	EditorInterface.edit_script(load(DOC), 1, 0, true)
	await frames(8)
	var scripts := EditorInterface.get_script_editor()
	var documents := one(scripts, "DocumentList")
	var list := one(documents, "ItemList") as ItemList
	if list == null or list.item_count == 0:
		result(false)
		return
	list.item_clicked.emit(0, Vector2.ZERO, MOUSE_BUTTON_RIGHT)
	var document := accepted(documents, 1, "document:" + DOC + ":" + DOC, 1)
	scripts.goto_help("class_name:Node")
	await frames(8)
	list.item_clicked.emit(0, Vector2.ZERO, MOUSE_BUTTON_RIGHT)
	var help := accepted(documents, 1, "document:help:Node:", 2)
	var filesystem := EditorInterface.get_file_system_dock()
	var tree := one(filesystem, "Tree") as Tree
	if tree == null:
		result(false)
		return
	tree.empty_clicked.emit(Vector2.ZERO, MOUSE_BUTTON_RIGHT)
	var create_root := accepted(filesystem, 2, "create:res://:true", 1)
	filesystem.navigate_to_path(DOC)
	await frames(8)
	tree.item_mouse_selected.emit(Vector2.ZERO, MOUSE_BUTTON_RIGHT)
	var create_folder := accepted(filesystem, 2, "create:res://folder:false", 2)
	var ids := plugin_ids()
	unregister()
	await frames(6)
	tabs.ensure_tab_visible(first)
	press_tab_menu(tabs, tabs.get_tab_rect(first).get_center())
	await frames(3)
	var removed_scene := menu_item(scene_tabs).is_empty()
	hide_menus(scene_tabs)
	list.item_clicked.emit(0, Vector2.ZERO, MOUSE_BUTTON_RIGHT)
	await frames(3)
	var removed_document := menu_item(documents).is_empty()
	hide_menus(documents)
	tree.empty_clicked.emit(Vector2.ZERO, MOUSE_BUTTON_RIGHT)
	await frames(3)
	var removed_create := menu_item(filesystem).is_empty()
	hide_menus(filesystem)
	var freed := await released(ids)
	await frames(6)
	var cleanup := removed_scene and removed_document and removed_create and freed
	print("PATH_MENU_CLEANUP scene=", removed_scene, " document=", removed_document, " create=", removed_create, " freed=", freed)
	print("CSHARP_EDITOR_PATH_MENUS_SHARED scene=", scene, " active_scene=", active_scene, " empty_scene=", empty_scene,
		" document=", document, " help=", help, " create_root=", create_root, " create_folder=", create_folder, " cleanup=", cleanup)
	result(scene and active_scene and empty_scene and document and help and create_root and create_folder and cleanup)

func plugin_ids() -> Array[int]:
	var ids: Array[int] = []
	for subject in plugins:
		ids.append(subject.get_instance_id())
	return ids

func accepted(scope: Node, plugin: int, expectation: String, count: int) -> bool:
	var item := menu_item(scope)
	var subject := plugins[plugin]
	var listed: Variant = subject.call(&"listed_context")
	if not item.is_empty():
		item.popup.id_pressed.emit(item.id)
		hide_menus(scope)
	var activated: Variant = subject.call(&"activated_context")
	var calls: Variant = subject.call(&"action_calls")
	print("PATH_MENU listed=", listed, " action=", activated, " count=", calls, " item=", not item.is_empty())
	return not item.is_empty() and listed == expectation and activated == expectation and calls == count

func result(passed: bool) -> void:
	print("CSHARP_EDITOR_PATH_MENUS_RESULT failures=", 0 if passed else 1)
	get_tree().quit(0 if passed else 1)

func one(scope: Node, type: String) -> Node:
	if scope == null:
		return null
	var found := scope.find_children("*", type, true, false)
	return found[0] if not found.is_empty() else null

func menu_item(scope: Node) -> Dictionary:
	for popup in scope.find_children("*", "PopupMenu", true, false):
		for i in range(popup.item_count):
			if popup.get_item_text(i) == LABEL:
				return {"popup": popup, "id": popup.get_item_id(i)}
	return {}

func hide_menus(scope: Node) -> void:
	for popup in scope.find_children("*", "PopupMenu", true, false):
		if popup.visible:
			popup.hide()

func press_tab_menu(tabs: TabBar, position: Vector2) -> void:
	var event := InputEventMouseButton.new()
	event.button_index = MOUSE_BUTTON_RIGHT
	event.pressed = true
	event.position = position
	tabs.gui_input.emit(event)

func frames(count: int) -> void:
	for tick in range(count):
		await get_tree().process_frame

func released(ids: Array[int]) -> bool:
	for tick in range(20):
		if ids.all(func(id: int): return not is_instance_id_valid(id)):
			return true
		if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
			var collector := Node.new()
			collector.set_script(load("res://scripts/BuildProfileLifetime.cs"))
			collector.call("CollectWrappers")
			collector.free()
		await get_tree().process_frame
	return false
