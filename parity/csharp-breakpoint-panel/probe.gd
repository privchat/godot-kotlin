@tool
extends EditorPlugin

const TARGET := "res://breakpoint_panel_target.gd"
const TRACE := &"publication_breakpoint_events"
const FIRST := 3
const SECOND := 6

func _enter_tree() -> void:
	_probe.call_deferred()

func _frames(count := 6) -> void:
	for frame in count:
		await get_tree().process_frame

func _file(tree: Tree) -> TreeItem:
	var root := tree.get_root()
	if root == null:
		return null
	for child in root.get_children():
		if child.get_text(0) == TARGET:
			return child
	return null

func _panel() -> Tree:
	for tree in EditorInterface.get_base_control().find_children("*", "Tree", true, false):
		if _file(tree) != null:
			return tree
	return null

func _row(tree: Tree, line: int) -> TreeItem:
	var item := _file(tree)
	if item != null:
		for row in item.get_children():
			if row.get_meta(&"line", -1) == line + 1:
				return row
	return null

func _action(tree: Tree, row: TreeItem, title: String) -> bool:
	row.select(0)
	tree.item_mouse_selected.emit(Vector2.ZERO, MOUSE_BUTTON_RIGHT)
	for menu in EditorInterface.get_base_control().find_children("*", "PopupMenu", true, false):
		for index in menu.item_count:
			if menu.get_item_text(index) == title:
				menu.id_pressed.emit(menu.get_item_id(index))
				menu.hide()
				return true
	return false

func _probe() -> void:
	await _frames(12)
	var target := load(TARGET) as Script
	var fixture := load("@SCRIPT@") as Script
	if target == null or fixture == null or not fixture.is_tool():
		_finish(false)
		return
	EditorInterface.edit_script(target, FIRST + 1, 0, false)
	await _frames()
	var editor := EditorInterface.get_script_editor().get_current_editor()
	var code := editor.get_base_editor() as CodeEdit if editor != null else null
	if code == null:
		_finish(false)
		return

	var all_passed := true
	for round in 2:
		Engine.set_meta(TRACE, "")
		var plugin := EditorDebuggerPlugin.new()
		plugin.set_script(fixture)
		var plugin_id := plugin.get_instance_id()
		add_debugger_plugin(plugin)
		code.set_line_as_breakpoint(FIRST, true)
		code.set_line_as_breakpoint(SECOND, true)
		await _frames()
		var panel := _panel()
		var first := _row(panel, FIRST) if panel != null else null
		var second := _row(panel, SECOND) if panel != null else null
		var seeded := first != null and second != null and code.is_line_breakpointed(FIRST) and code.is_line_breakpointed(SECOND)
		var ignored := false
		var removed := false
		var jumped := false
		var cleared := false
		if seeded:
			_file(panel).select(0)
			panel.item_activated.emit()
			ignored = Engine.get_meta(TRACE) == ""
			first.select(0)
			panel.item_activated.emit()
			await _frames()
			var expected_jump := "goto:%s:%d;" % [TARGET, FIRST]
			jumped = Engine.get_meta(TRACE) == expected_jump and code.get_caret_line() == FIRST
			first = _row(panel, FIRST)
			if first != null and _action(panel, first, "Delete Breakpoint"):
				await _frames()
				removed = (_row(panel, FIRST) == null and _row(panel, SECOND) != null
					and not code.is_line_breakpointed(FIRST) and code.is_line_breakpointed(SECOND)
					and Engine.get_meta(TRACE) == expected_jump + "set:%s:%d:false;" % [TARGET, FIRST])
			second = _row(panel, SECOND)
			if second != null and _action(panel, second, "Delete All Breakpoints"):
				await _frames()
				cleared = (_file(panel) == null and not code.is_line_breakpointed(SECOND)
					and Engine.get_meta(TRACE) == expected_jump + "set:%s:%d:false;clear;" % [TARGET, FIRST])
		remove_debugger_plugin(plugin)
		# Stock beta3 connects these panel signals in the native object's constructor.
		# Removing session registration does not disconnect them while a Ref still holds the plugin.
		var held_trace: String = str(Engine.get_meta(TRACE))
		code.set_line_as_breakpoint(FIRST, true)
		var held_panel := _panel()
		var held_row := _row(held_panel, FIRST) if held_panel != null else null
		var retained := false
		if held_row != null:
			held_row.select(0)
			held_panel.item_activated.emit()
			retained = Engine.get_meta(TRACE) == held_trace + "goto:%s:%d;" % [TARGET, FIRST]
		code.clear_breakpointed_lines()
		if "@SCRIPT@".ends_with(".cs"):
			plugin.call("dispose_reference")
		plugin = null
		await _frames()
		var released := not is_instance_id_valid(plugin_id)
		# Publish a new real row after teardown and verify activation cannot call the destroyed plugin.
		var inactive := false
		var prior: Variant = Engine.get_meta(TRACE)
		code.set_line_as_breakpoint(FIRST, true)
		var after := _panel()
		var after_row := _row(after, FIRST) if after != null else null
		if after_row != null:
			after_row.select(0)
			after.item_activated.emit()
			inactive = Engine.get_meta(TRACE) == prior
		code.clear_breakpointed_lines()
		print("CSHARP_BREAKPOINT_PANEL_ROUND round=", round, " seeded=", seeded, " ignored=", ignored,
			" jumped=", jumped, " removed=", removed, " cleared=", cleared, " retained=", retained, " released=", released, " inactive=", inactive)
		all_passed = seeded and ignored and jumped and removed and cleared and retained and released and inactive and all_passed
	Engine.remove_meta(TRACE)
	_finish(all_passed)

func _finish(passed: bool) -> void:
	print("CSHARP_BREAKPOINT_PANEL_RESULT failures=", 0 if passed else 1)
	get_tree().quit(0 if passed else 1)
