@tool
extends EditorPlugin

const SCRIPT := "@SCRIPT@"
const LABEL := "Apply object menu action"
var canvas: EditorContextMenuPlugin
var inspector: EditorContextMenuPlugin

func _enter_tree() -> void:
	var script := load(SCRIPT) as Script
	if script != null and script.can_instantiate() and script.is_tool():
		canvas = EditorContextMenuPlugin.new()
		canvas.set_script(script)
		add_context_menu_plugin(EditorContextMenuPlugin.CONTEXT_SLOT_2D_EDITOR, canvas)
		inspector = EditorContextMenuPlugin.new()
		inspector.set_script(script)
		add_context_menu_plugin(EditorContextMenuPlugin.CONTEXT_SLOT_INSPECTOR_PROPERTY, inspector)
	run.call_deferred()

func _exit_tree() -> void:
	unregister()

func unregister() -> void:
	if canvas != null:
		remove_context_menu_plugin(canvas)
		canvas = null
	if inspector != null:
		remove_context_menu_plugin(inspector)
		inspector = null

func run() -> void:
	await frames(12)
	EditorInterface.open_scene_from_path("res://sample.tscn")
	EditorInterface.set_main_screen_editor("2D")
	await frames(12)
	var root := EditorInterface.get_edited_scene_root()
	var dock := one(EditorInterface.get_base_control(), "CanvasItemEditor")
	var viewport := one(dock, "CanvasItemEditorViewport") as Control
	if root == null or viewport == null or canvas == null or inspector == null:
		result(false)
		return
	var overlay := root.get_node("Overlay") as CanvasItem
	var backdrop := root.get_node("Backdrop") as CanvasItem
	var menu := canvas_menu(dock, viewport)
	activate(menu, dock)
	var hit: bool = not menu.is_empty() and canvas.call(&"listed_context") == "canvas:Overlay,Backdrop" \
		and canvas.call(&"activated_context") == "canvas:Overlay,Backdrop" \
		and overlay.get_meta(&"object_menu_marks", 0) == 1 and backdrop.get_meta(&"object_menu_marks", 0) == 1
	var position: bool = canvas.call(&"position_matches")
	menu = canvas_menu(dock, viewport)
	overlay.free()
	activate(menu, dock)
	var stale_canvas: bool = not menu.is_empty() and canvas.call(&"action_calls") == 1 and backdrop.get_meta(&"object_menu_marks", 0) == 1
	backdrop.hide()
	await frames(4)
	menu = canvas_menu(dock, viewport)
	var empty: bool = menu.is_empty() and canvas.call(&"listed_context") == "canvas:" and canvas.call(&"action_calls") == 1
	hide_menus(dock)
	backdrop.show()
	EditorInterface.edit_node(root)
	EditorInterface.inspect_object(root)
	await frames(12)
	var row := amount_row()
	if row == null:
		result(false)
		return
	menu = property_menu(row)
	activate(menu, row)
	var edited: bool = not menu.is_empty() and inspector.call(&"listed_context") == "property:amount:Author" \
		and inspector.call(&"activated_context") == "property:amount:Author" and root.get(&"amount") == 4.5
	var manager := EditorInterface.get_editor_undo_redo()
	var undo := manager.get_history_undo_redo(manager.get_object_history_id(root))
	var history := false
	if undo != null:
		undo.undo()
		var restored: bool = root.get(&"amount") == 1.25
		undo.redo()
		history = restored and root.get(&"amount") == 4.5
	await frames(4)
	menu = property_menu(row)
	row.set_object_and_property(root, &"other")
	activate(menu, row)
	var rebound: bool = not menu.is_empty() and inspector.call(&"action_calls") == 1 \
		and root.get(&"amount") == 4.5 and root.get(&"other") == 0.0
	row.set_object_and_property(root, &"amount")
	await frames(4)
	menu = property_menu(row)
	row.read_only = true
	activate(menu, row)
	row.read_only = false
	var readonly: bool = not menu.is_empty() and inspector.call(&"action_calls") == 2 and root.get(&"amount") == 4.5
	var plugin_ids: Array[int] = [canvas.get_instance_id(), inspector.get_instance_id()]
	unregister()
	await frames(6)
	var removed_canvas := canvas_menu(dock, viewport).is_empty()
	hide_menus(dock)
	await frames(4)
	var removed_inspector := property_menu(row).is_empty()
	hide_menus(row)
	var freed := await released(plugin_ids)
	await frames(6)
	var cleanup := removed_canvas and removed_inspector and freed
	print("R160_MENU_STATES canvas=", canvas, " row=", row.get_edited_property(), " target=", row.get_edited_object(),
		" amount=", root.get(&"amount"), " freed=", freed)
	print("CSHARP_EDITOR_OBJECT_MENUS_SHARED hit=", hit, " position=", position, " stale_canvas=", stale_canvas,
		" empty=", empty, " edited=", edited, " history=", history, " rebound=", rebound,
		" readonly=", readonly, " cleanup=", cleanup)
	result(hit and position and stale_canvas and empty and edited and history and rebound and readonly and cleanup)

func result(passed: bool) -> void:
	print("CSHARP_EDITOR_OBJECT_MENUS_RESULT failures=", 0 if passed else 1)
	get_tree().quit(0 if passed else 1)

func frames(count: int) -> void:
	for tick in range(count):
		await get_tree().process_frame

func one(scope: Node, type: String) -> Node:
	if scope == null:
		return null
	var found := scope.find_children("*", type, true, false)
	return found[0] if not found.is_empty() else null

func button(position: Vector2, pressed: bool) -> InputEventMouseButton:
	var event := InputEventMouseButton.new()
	event.position = position
	event.global_position = position
	event.button_index = MOUSE_BUTTON_RIGHT
	event.pressed = pressed
	return event

func canvas_menu(dock: Node, viewport: Control) -> Dictionary:
	viewport.gui_input.emit(button(Vector2(30, 30), true))
	return menu_item(dock)

func amount_row() -> EditorProperty:
	for row: EditorProperty in EditorInterface.get_inspector().find_children("*", "EditorProperty", true, false):
		if row.get_edited_property() == &"amount" and row.is_visible_in_tree():
			return row
	return null

func property_menu(row: EditorProperty) -> Dictionary:
	var point: Vector2 = row.get_global_transform_with_canvas() * Vector2(15, row.size.y * 0.5)
	row.get_viewport().push_input(button(point, true), true)
	var entry := menu_item(row)
	row.get_viewport().push_input(button(point, false), true)
	return entry

func menu_item(scope: Node) -> Dictionary:
	for popup in scope.find_children("*", "PopupMenu", true, false):
		for i in range(popup.item_count):
			if popup.get_item_text(i) == LABEL:
				return {"popup": popup, "id": popup.get_item_id(i)}
	return {}

func activate(entry: Dictionary, scope: Node) -> void:
	if not entry.is_empty():
		entry.popup.id_pressed.emit(entry.id)
	hide_menus(scope)

func hide_menus(scope: Node) -> void:
	for popup in scope.find_children("*", "PopupMenu", true, false):
		if popup.visible:
			popup.hide()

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
