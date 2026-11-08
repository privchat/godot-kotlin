@tool
extends EditorPlugin

const MENU_LABEL := "Compare Script Buffer with Git Index"

var _panel: TextEdit


func _enter_tree() -> void:
	add_tool_menu_item(MENU_LABEL, _compare_current_buffer)


func _exit_tree() -> void:
	remove_tool_menu_item(MENU_LABEL)
	if is_instance_valid(_panel):
		remove_control_from_bottom_panel(_panel)
		_panel.free()
		_panel = null


func _compare_current_buffer() -> void:
	var script_editor := EditorInterface.get_script_editor()
	var script := script_editor.get_current_script()
	var editor := script_editor.get_current_editor()
	var code := editor.get_base_editor() as CodeEdit if editor != null else null
	if script == null or code == null or not script.resource_path.begins_with("res://") or "::" in script.resource_path:
		_show_result("Open a project script in the Script Editor first.")
		return

	var path := script.resource_path
	var adapter: Object
	if ClassDB.class_exists(&"KotlinGitStatus") and ClassDB.can_instantiate(&"KotlinGitStatus"):
		adapter = ClassDB.instantiate(&"KotlinGitStatus")
	if adapter == null or not adapter.has_method(&"indexed_buffer_diff"):
		if adapter != null:
			adapter.free()
		_show_result("Kotlin Git buffer diff is unavailable in this editor.")
		return

	var diff: Dictionary = adapter.call(&"indexed_buffer_diff", path, code.text)
	adapter.free()
	if not diff.get("ok", false):
		_show_result(path + "\nGit could not compare this buffer with the index.")
		return

	var hunks: Array = diff["hunks"]
	if hunks.is_empty():
		_show_result(path + "\nThe buffer matches the Git index.")
		return

	var rows := PackedStringArray([path])
	for hunk: Dictionary in hunks:
		rows.append("@@ -%d,%d +%d,%d @@" % [hunk["old_start"], hunk["old_lines"], hunk["new_start"], hunk["new_lines"]])
		for line: Dictionary in hunk["diff_lines"]:
			rows.append(str(line["status"]) + str(line["content"]))
	_show_result("\n".join(rows))


func _show_result(result: String) -> void:
	if not is_instance_valid(_panel):
		_panel = TextEdit.new()
		_panel.name = &"KotlinGitBufferDiff"
		_panel.editable = false
		_panel.custom_minimum_size.y = 180
		add_control_to_bottom_panel(_panel, "Git Buffer Diff")
	_panel.text = result
	make_bottom_panel_item_visible(_panel)
