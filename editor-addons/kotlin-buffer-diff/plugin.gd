@tool
extends EditorPlugin

const MENU_LABEL := "Compare Script Buffer with Git Index"
const BRANCH_MENU_LABEL := "Compare Local Git Branch"
const TRACKER_MENU_LABEL := "Preview Linked Git Pull"

var _panel: TextEdit
var _branch_dialog: ConfirmationDialog
var _branch_input: LineEdit
var _previewing_tracker := false


func _enter_tree() -> void:
	add_tool_menu_item(MENU_LABEL, _compare_current_buffer)
	add_tool_menu_item(BRANCH_MENU_LABEL, _open_branch_dialog)
	add_tool_menu_item(TRACKER_MENU_LABEL, _open_tracker_dialog)


func _exit_tree() -> void:
	remove_tool_menu_item(MENU_LABEL)
	remove_tool_menu_item(BRANCH_MENU_LABEL)
	remove_tool_menu_item(TRACKER_MENU_LABEL)
	if is_instance_valid(_branch_dialog):
		_branch_dialog.free()
		_branch_dialog = null
		_branch_input = null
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
	var adapter := _git_adapter(&"indexed_buffer_diff")
	if adapter == null:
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


func _open_branch_dialog() -> void:
	_open_revision_dialog(false)


func _open_tracker_dialog() -> void:
	_open_revision_dialog(true)


func _open_revision_dialog(preview_tracker: bool) -> void:
	if not is_instance_valid(_branch_dialog):
		_branch_dialog = ConfirmationDialog.new()
		_branch_input = LineEdit.new()
		_branch_input.max_length = 1024
		_branch_input.custom_minimum_size.x = 320
		_branch_dialog.add_child(_branch_input)
		_branch_dialog.confirmed.connect(_compare_branch)
		EditorInterface.get_base_control().add_child(_branch_dialog)
	if _previewing_tracker != preview_tracker:
		_branch_input.clear()
	_previewing_tracker = preview_tracker
	_branch_dialog.name = &"KotlinGitPullPreview" if preview_tracker else &"KotlinGitBranchComparison"
	_branch_dialog.title = TRACKER_MENU_LABEL if preview_tracker else BRANCH_MENU_LABEL
	_branch_dialog.dialog_text = ("Compare the checkout with an already-fetched tracker."
		if preview_tracker else "Compare the current commit with a local branch.")
	_branch_dialog.ok_button_text = "Preview" if preview_tracker else "Compare"
	_branch_input.name = &"KotlinGitTrackerInput" if preview_tracker else &"KotlinGitBranchInput"
	_branch_input.placeholder_text = "refs/remotes/origin/main" if preview_tracker else "Local branch name"
	_branch_dialog.popup_centered()
	_branch_input.grab_focus()


func _compare_branch() -> void:
	var branch := _branch_input.text
	var method := &"preview_linked_tracker" if _previewing_tracker else &"compare_local_branch"
	var adapter := _git_adapter(method)
	if adapter == null:
		_show_result("Kotlin Git branch comparison is unavailable in this editor.")
		return
	var comparison: Dictionary = adapter.call(method, branch)
	adapter.free()
	if not comparison.get("ok", false):
		_show_result("Git could not preview this tracker. Use an exact local ref in a registered linked worktree."
			if _previewing_tracker else "Git could not compare this local branch. Check the name and the comparison size.")
		return
	var heading := "%s → %s (%s)" % [comparison["current"], branch, comparison["target"]]
	if _previewing_tracker:
		var relations := {
			"same-commit": "The tracker already matches the checked-out commit.",
			"same-tree": "The tracker is ahead and the committed trees match.",
			"fast-forward": "The tracker is ahead and changes the committed tree.",
			"not-fast-forward": "The tracker cannot fast-forward the checked-out commit.",
		}
		heading += "\n" + relations[comparison["relation"]]
	var patch: String = comparison["patch"]
	_show_result(heading + "\n" + (patch if not patch.is_empty() else "The committed trees match."))

func _git_adapter(method: StringName) -> Object:
	if not ClassDB.class_exists(&"KotlinGitStatus") or not ClassDB.can_instantiate(&"KotlinGitStatus"):
		return null
	var adapter := ClassDB.instantiate(&"KotlinGitStatus")
	if adapter == null:
		return null
	if not adapter.has_method(method):
		adapter.free()
		return null
	return adapter


func _show_result(result: String) -> void:
	if not is_instance_valid(_panel):
		_panel = TextEdit.new()
		_panel.name = &"KotlinGitBufferDiff"
		_panel.editable = false
		_panel.custom_minimum_size.y = 180
		add_control_to_bottom_panel(_panel, "Git Diff")
	_panel.text = result
	make_bottom_panel_item_visible(_panel)
