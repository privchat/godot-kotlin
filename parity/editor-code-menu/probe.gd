@tool
extends EditorPlugin

const SCRIPT := "@SCRIPT@"
const FIRST := "res://buffer_a.gd"
const SECOND := "res://buffer_b.gd"
const LABEL := "Transform selected token"
var plugin: EditorContextMenuPlugin

func _enter_tree() -> void:
	var script := load(SCRIPT) as Script
	if script != null and script.can_instantiate() and script.is_tool():
		plugin = EditorContextMenuPlugin.new()
		plugin.set_script(script)
		add_context_menu_plugin(EditorContextMenuPlugin.CONTEXT_SLOT_SCRIPT_EDITOR_CODE, plugin)
	run.call_deferred()

func _exit_tree() -> void:
	unregister()

func unregister() -> void:
	if plugin != null:
		remove_context_menu_plugin(plugin)
		plugin = null

func run() -> void:
	await frames(12)
	var first := await open_code(FIRST)
	if plugin == null or first == null:
		result(false)
		return
	var authored := first.text
	first.select(1, 4, 1, 9)
	var menu := open_menu(first)
	print("CODE_MENU_LIST id=", item(menu), " native_selection=", first.get_selected_text(0), " listed=", plugin.call(&"listed_selection"))
	var listed: bool = item(menu) >= 0 and plugin.call(&"listed_selection") == "res://buffer_a.gd:1:4:9:alpha"
	activate(menu)
	var expected := authored.replace("alpha", "ALPHA")
	var edit: bool = first.text == expected and plugin.call(&"replacement_count") == 1
	first.undo()
	var undone := first.text == authored
	first.redo()
	var history := undone and first.text == expected
	first.select(2, 2, 2, 6)
	menu = open_menu(first)
	var stale_listed := item(menu) >= 0 and first.get_selected_text(0) == "beta"
	first.insert_text(" changed", 1, first.get_line(1).length())
	var edited_by_user := first.text
	var new_version := first.get_version()
	var selection_preserved := first.get_selected_text(0) == "beta"
	activate(menu)
	var stale: bool = stale_listed and selection_preserved and first.text == edited_by_user \
		and first.get_version() == new_version and plugin.call(&"replacement_count") == 1 \
		and plugin.call(&"activation_count") == 2
	first.select(2, 2, 2, 6)
	menu = open_menu(first)
	var readonly_listed := item(menu) >= 0
	first.editable = false
	activate(menu)
	first.editable = true
	var readonly: bool = readonly_listed and first.text == edited_by_user and plugin.call(&"replacement_count") == 1 \
		and plugin.call(&"activation_count") == 3
	first.select(2, 2, 2, 6)
	first.add_caret(1, 2)
	menu = open_menu(first)
	var multi: bool = first.get_caret_count() == 2 and item(menu) < 0
	dismiss(menu)
	first.remove_secondary_carets()
	first.select(2, 2, 2, 6)
	menu = open_menu(first)
	var tab_listed := item(menu) >= 0
	var second := await open_code(SECOND)
	if second == null:
		result(false)
		return
	var unchanged_second := second.text
	activate(menu)
	var tab: bool = tab_listed and first.text == edited_by_user and second.text == unchanged_second \
		and plugin.call(&"activation_count") == 3
	first = await open_code(FIRST)
	if first == null:
		result(false)
		return
	first.select(2, 2, 2, 6)
	menu = open_menu(first)
	activate(menu)
	var reopened: bool = first.text == edited_by_user.replace("beta", "BETA") and second.text == unchanged_second \
		and plugin.call(&"replacement_count") == 2
	var ref := weakref(plugin)
	unregister()
	first.select(2, 2, 2, 6)
	menu = open_menu(first)
	var removed := item(menu) < 0
	dismiss(menu)
	var cleanup: bool = removed and await released(ref)
	var disk: bool = FileAccess.get_file_as_string(FIRST) == authored and FileAccess.get_file_as_string(SECOND) == unchanged_second
	print("CSHARP_EDITOR_CODE_MENU_SHARED listed=", listed, " edit=", edit, " history=", history, " stale=", stale,
		" readonly=", readonly, " multi=", multi, " off_tab=", tab, " reopened=", reopened,
		" cleanup=", cleanup, " disk=", disk)
	result(listed and edit and history and stale and readonly and multi and tab and reopened and cleanup and disk)

func result(passed: bool) -> void:
	print("CSHARP_EDITOR_CODE_MENU_RESULT failures=", 0 if passed else 1)
	get_tree().quit(0 if passed else 1)

func frames(count: int) -> void:
	for tick in range(count):
		await get_tree().process_frame

func open_code(path: String) -> CodeEdit:
	EditorInterface.edit_script(load(path), 2, 0, true)
	await frames(6)
	var scripts := EditorInterface.get_script_editor()
	var resource := scripts.get_current_script()
	var current := scripts.get_current_editor()
	return current.get_base_editor() as CodeEdit if resource != null and resource.resource_path == path and current != null else null

func open_menu(code: CodeEdit) -> PopupMenu:
	var event := InputEventKey.new()
	event.keycode = KEY_MENU
	event.pressed = true
	code.gui_input.emit(event)
	var tab := EditorInterface.get_script_editor().get_current_editor()
	var other: PopupMenu
	for popup in tab.find_children("*", "PopupMenu", true, false):
		if item(popup) >= 0:
			return popup
		if popup.visible and popup.item_count > 0:
			other = popup
	return other

func item(menu: PopupMenu) -> int:
	if menu != null:
		for index in range(menu.item_count):
			if menu.get_item_text(index) == LABEL:
				return menu.get_item_id(index)
	return -1

func activate(menu: PopupMenu) -> void:
	var id := item(menu)
	if id >= 0:
		menu.id_pressed.emit(id)
	dismiss(menu)

func dismiss(menu: PopupMenu) -> void:
	if menu != null:
		menu.hide()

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
