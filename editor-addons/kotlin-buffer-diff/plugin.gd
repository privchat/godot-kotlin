@tool
extends EditorPlugin

const CARRIAGE_RETURN_LEGEND := "Carriage returns are shown as \\r. Literal backslashes are doubled."

const MENU_LABEL := "Compare Script Buffer with Git Index"
const BRANCH_MENU_LABEL := "Compare Local Git Branch"
const TRACKER_MENU_LABEL := "Preview Linked Git Pull"
const APPLY_TRACKER_MENU_LABEL := "Apply Previewed Same-Tree Git Pull"
const APPLY_FILE_MENU_LABEL := "Verify and Apply Linked Git Files"
const APPLY_EXPANDED_FILE_MENU_LABEL := "Verify and Apply Expanded Linked Git Files"
const APPLY_LARGER_FILE_MENU_LABEL := "Verify and Apply Larger Linked Git Files"
const RECOVERY_MENU_LABEL := "Inspect Linked Git Pull Recovery"
const EXPORT_MENU_LABEL := "Export Inspected Linked Pull Archive"
const RETIRE_MENU_LABEL := "Move Settled Linked Pull to History"
const PENDING_MENU_LABEL := "Recover Inspected Pending Pull"
const SUBMODULE_PREFLIGHT_MENU_LABEL := "Preflight Local Git Submodule Updates"
const SUBMODULE_PLAN_MENU_LABEL := "Inspect Local Git Submodule Update Plan"
const SUBMODULE_PROGRESS_MENU_LABEL := "Check Local Git Submodule Plan Progress"
const SUBMODULE_STEP_MENU_LABEL := "Apply Next Local Git Submodule Plan Step"
const SUBMODULE_RESUME_MENU_LABEL := "Resume Saved Local Git Submodule Plan"
const SUBMODULE_RECORD_MENU_LABEL := "Apply Next Submodule Step with Recovery Record"
const SUBMODULE_RECEIPT_MENU_LABEL := "Inspect Latest Submodule Step Recovery Record"
const SUBMODULE_RETRY_MENU_LABEL := "Retry Recorded Local Submodule Step"
const SUBMODULE_CONTINUE_MENU_LABEL := "Continue Recorded Local Submodule Group"
const SUBMODULE_GROUP_ROLLBACK_MENU_LABEL := "Restore Previous Recorded Submodule in Group"
const SUBMODULE_GROUP_ROLLBACK_ALL_MENU_LABEL := "Restore All Verified Recorded Submodules"
const SUBMODULE_GROUP_APPLY_MENU_LABEL := "Apply Verified Local Submodule Group"
const SUBMODULE_GROUP_CONTINUE_ALL_MENU_LABEL := "Continue Verified Local Submodule Group"
const SUBMODULE_ROLLBACK_MENU_LABEL := "Restore Original Recorded Submodule Checkout"
const SUBMODULE_FINISH_MENU_LABEL := "Finish Interrupted Detached Submodule Checkout"
const SUBMODULE_REWIND_MENU_LABEL := "Restore Detached Submodule HEAD for Original Files"
const SUBMODULE_RESTORE_INDEX_MENU_LABEL := "Restore Recorded Submodule Index for Original Files"
const SUBMODULE_FINISH_INDEX_MENU_LABEL := "Finish Recorded Submodule Index for Target Files"
const SUBMODULE_REPAIR_INDEX_MENU_LABEL := "Repair Mixed Recorded Submodule Index"
const SUBMODULE_RECOVER_SHARED_INDEX_MENU_LABEL := "Recover Missing Submodule Shared Index"
const SUBMODULE_FINISH_WHOLE_MENU_LABEL := "Finish Complete Interrupted Submodule Step"
const SUBMODULE_RESTORE_WHOLE_MENU_LABEL := "Restore Complete Interrupted Submodule Step"
const SUBMODULE_RESTORE_SHARED_INDEX_BACKUP_LABEL := "Restore Submodule Shared Index from Backup"
const SUBMODULE_RECOVER_DIRECTORY_MENU_LABEL := "Recover Missing Submodule Target Directory"
const SUBMODULE_RECOVER_ORIGINAL_DIRECTORY_MENU_LABEL := "Recover Missing Submodule Original Directory"
const SUBMODULE_RECOVER_ORIGINAL_FILE_MENU_LABEL := "Recover Missing Submodule Original File"
const SUBMODULE_REWIND_FILE_MENU_LABEL := "Restore Interrupted Submodule Original File"
const SUBMODULE_COMPLETE_FILE_MENU_LABEL := "Complete Interrupted Submodule Target File"
const SUBMODULE_RECOVER_FILE_MENU_LABEL := "Recover Missing Submodule Target File"
const SUBMODULE_FIND_RETAINED_MENU_LABEL := "Find Retained Submodule File by Receipt"
const SUBMODULE_EXPORT_RETAINED_MENU_LABEL := "Export Retained Submodule Exchange File"
const SUBMODULE_EXPORT_MIXED_MENU_LABEL := "Export Mixed Recorded Submodule Files"
const SUBMODULE_PARTIAL_ACTIONS := {
	"finish": {
		"title": SUBMODULE_FINISH_MENU_LABEL, "state": "finished",
		"prompt": "Finish the recorded detached checkout. Only Git HEAD will advance.",
		"success": "Finished the interrupted detached checkout: ",
		"refusal": "Git refused to finish the interrupted checkout. ",
	},
	"recover-target-directory": {
		"title": SUBMODULE_RECOVER_DIRECTORY_MENU_LABEL, "state": "target-directory-recovered",
		"prompt": "Create only the missing target directory. Existing files, the index, and HEAD stay in place.",
		"success": "Recovered the missing target directory in ",
		"refusal": "Git refused to recover the missing target directory. ",
	},
	"recover-original-directory": {
		"title": SUBMODULE_RECOVER_ORIGINAL_DIRECTORY_MENU_LABEL, "state": "original-directory-recovered",
		"prompt": "Create only the missing original directory. Existing files, the index, and HEAD stay in place.",
		"success": "Recovered the missing original directory in ",
		"refusal": "Git refused to recover the missing original directory. ",
	},
	"recover-original-file": {
		"title": SUBMODULE_RECOVER_ORIGINAL_FILE_MENU_LABEL, "state": "original-file-recovered",
		"prompt": "Create only the missing original file. Existing files, the index, and HEAD stay in place.",
		"success": "Recovered the missing original file in ",
		"refusal": "Git refused to recover the missing original file. ",
	},
	"complete-original-file": {
		"title": SUBMODULE_REWIND_FILE_MENU_LABEL, "state": "original-file-completed",
		"prompt": "Install the verified original bytes and retain the target file. The index and HEAD stay in place.",
		"success": "Restored the interrupted original file in ",
		"refusal": "Git refused to restore the interrupted original file. ",
	},
	"complete-target-file": {
		"title": SUBMODULE_COMPLETE_FILE_MENU_LABEL, "state": "target-file-completed",
		"prompt": "Install the verified target bytes and retain the original file. The index and HEAD stay in place.",
		"success": "Completed the interrupted target file in ",
		"refusal": "Git refused to complete the interrupted target file. ",
	},
	"recover-target-file": {
		"title": SUBMODULE_RECOVER_FILE_MENU_LABEL, "state": "target-file-recovered",
		"prompt": "Create only the missing target file. Existing files, the index, and HEAD stay in place.",
		"success": "Recovered the missing target file in ",
		"refusal": "Git refused to recover the missing target file. ",
	},
	"rewind": {
		"title": SUBMODULE_REWIND_MENU_LABEL, "state": "rewound",
		"prompt": "Restore the recorded original checkout. Only Git HEAD will move back.",
		"success": "Restored the original detached HEAD: ",
		"refusal": "Git refused to restore the original detached HEAD. ",
	},
	"repair-index": {
		"title": SUBMODULE_REPAIR_INDEX_MENU_LABEL, "state": "index-repaired",
		"prompt": "Only the Git index will change.",
		"success": "Repaired the mixed submodule index: ",
		"refusal": "Git refused to repair the mixed submodule index. ",
	},
	"finish-whole": {
		"title": SUBMODULE_FINISH_WHOLE_MENU_LABEL, "state": "whole-checkout-finished",
		"prompt": "Verify all target files, finish staging, then advance detached HEAD. Working files stay in place.",
		"success": "Finished the interrupted submodule index and detached HEAD: ",
		"refusal": "Git refused to finish the complete interrupted submodule step. ",
	},
	"restore-whole": {
		"title": SUBMODULE_RESTORE_WHOLE_MENU_LABEL, "state": "whole-checkout-restored",
		"prompt": "Verify all original files, restore the exact original index, then move detached HEAD back. Working files stay in place.",
		"success": "Restored the interrupted submodule index and detached HEAD: ",
		"refusal": "Git refused to restore the complete interrupted submodule step. ",
	},
	"recover-shared-index": {
		"title": SUBMODULE_RECOVER_SHARED_INDEX_MENU_LABEL, "state": "shared-index-recovered",
		"prompt": "Restore the exact missing shared index. The primary index, HEAD and working files stay in place.",
		"success": "Recovered the missing submodule shared index: ",
		"refusal": "Git refused to recover the missing shared index. ",
	},
	"finish-index": {
		"title": SUBMODULE_FINISH_INDEX_MENU_LABEL, "state": "index-finished",
		"prompt": "Stage the verified target files. Only the Git index will change.",
		"success": "Finished the target submodule index entries: ",
		"refusal": "Git refused to finish the target submodule index. ",
	},
	"restore-index": {
		"title": SUBMODULE_RESTORE_INDEX_MENU_LABEL, "state": "index-restored",
		"prompt": "Restore the recorded original stage-zero entries. Only the Git index will change.",
		"success": "Restored the original submodule index entries: ",
		"refusal": "Git refused to restore the original submodule index. ",
	},
}
const SUBMODULE_GROUP_LIMIT := 16
const SUBMODULE_PATH_LIMIT := 1024
const LinkedPull := preload("linked_pull.gd")
const SubmodulePlan := preload("submodule_plan.gd")

var _panel: TextEdit
var _branch_dialog: ConfirmationDialog
var _branch_input: LineEdit
var _previewing_tracker := false
var _apply_dialog: ConfirmationDialog
var _tracker_snapshot := PackedStringArray()
var _file_snapshot := PackedStringArray()
var _file_confirmation: Dictionary
var _file_dialog: ConfirmationDialog
var _file_paths: TextEdit
var _recovery_dialog: ConfirmationDialog
var _recovery_mode: OptionButton
var _recovery_id: LineEdit
var _inspected_archive: Dictionary
var _export_dialog: ConfirmationDialog
var _export_selection: OptionButton
var _export_directory: LineEdit
var _retire_dialog: ConfirmationDialog
var _retire_snapshot: Dictionary
var _inspected_pending: Dictionary
var _pending_snapshot: Dictionary
var _pending_dialog: ConfirmationDialog
var _pending_choice: OptionButton
var _submodule_dialog: ConfirmationDialog
var _submodule_paths: TextEdit
var _submodule_authorized_source: CheckBox
var _submodule_plan_mode := false
var _submodule_plan_paths := PackedStringArray()
var _submodule_plan: Dictionary
var _submodule_plan_inspected := false
var _submodule_step: Dictionary
var _submodule_step_dialog: ConfirmationDialog
var _submodule_step_paths: TextEdit
var _submodule_shared_backup_dialog: ConfirmationDialog
var _submodule_shared_backup_path: LineEdit
var _submodule_retained_lookup: ConfirmationDialog
var _submodule_retained_lookup_input: LineEdit
var _submodule_retained_exact := false
var _submodule_retained_dialog: ConfirmationDialog
var _submodule_retained_choice: OptionButton
var _submodule_retained_directory: LineEdit
var _submodule_retained_receipt := ""
var _submodule_export_dialog: ConfirmationDialog
var _submodule_export_directory: LineEdit
var _submodule_export_snapshot: PackedStringArray


func _enter_tree() -> void:
	add_tool_menu_item(MENU_LABEL, _compare_current_buffer)
	add_tool_menu_item(BRANCH_MENU_LABEL, _open_branch_dialog)
	add_tool_menu_item(TRACKER_MENU_LABEL, _open_tracker_dialog)
	add_tool_menu_item(APPLY_TRACKER_MENU_LABEL, _confirm_same_tree_pull)
	add_tool_menu_item(APPLY_FILE_MENU_LABEL, _confirm_file_pull.bind(LinkedPull.FileSet.AUTOMATIC))
	add_tool_menu_item(APPLY_EXPANDED_FILE_MENU_LABEL, _confirm_file_pull.bind(LinkedPull.FileSet.EXPANDED))
	add_tool_menu_item(APPLY_LARGER_FILE_MENU_LABEL, _confirm_file_pull.bind(LinkedPull.FileSet.LARGER))
	add_tool_menu_item(RECOVERY_MENU_LABEL, _open_recovery_dialog)
	add_tool_menu_item(EXPORT_MENU_LABEL, _open_archive_export)
	add_tool_menu_item(RETIRE_MENU_LABEL, _confirm_archive_retirement)
	add_tool_menu_item(PENDING_MENU_LABEL, _confirm_pending_recovery)
	add_tool_menu_item(SUBMODULE_PREFLIGHT_MENU_LABEL, _open_submodule_preflight)
	add_tool_menu_item(SUBMODULE_PLAN_MENU_LABEL, _open_submodule_preflight.bind(true))
	add_tool_menu_item(SUBMODULE_PROGRESS_MENU_LABEL, _check_submodule_plan_progress)
	add_tool_menu_item(SUBMODULE_STEP_MENU_LABEL, _confirm_submodule_step)
	add_tool_menu_item(SUBMODULE_RESUME_MENU_LABEL, _confirm_submodule_step.bind(true))
	add_tool_menu_item(SUBMODULE_RECORD_MENU_LABEL, _confirm_submodule_step.bind(false, true))
	add_tool_menu_item(SUBMODULE_RECEIPT_MENU_LABEL, _inspect_submodule_step_receipt)
	add_tool_menu_item(SUBMODULE_RETRY_MENU_LABEL, _confirm_recorded_submodule_step)
	add_tool_menu_item(SUBMODULE_CONTINUE_MENU_LABEL, _confirm_recorded_submodule_continuation)
	add_tool_menu_item(SUBMODULE_GROUP_ROLLBACK_MENU_LABEL, _confirm_recorded_group_rollback)
	add_tool_menu_item(SUBMODULE_GROUP_ROLLBACK_ALL_MENU_LABEL, _confirm_all_recorded_group_rollback)
	add_tool_menu_item(SUBMODULE_GROUP_APPLY_MENU_LABEL, _confirm_all_submodule_updates)
	add_tool_menu_item(SUBMODULE_GROUP_CONTINUE_ALL_MENU_LABEL, _confirm_all_submodule_updates.bind(true))
	add_tool_menu_item(SUBMODULE_ROLLBACK_MENU_LABEL, _confirm_recorded_submodule_rollback)
	add_tool_menu_item(SUBMODULE_FINISH_MENU_LABEL, _confirm_partial_submodule_step)
	add_tool_menu_item(SUBMODULE_FINISH_WHOLE_MENU_LABEL, _confirm_partial_submodule_step.bind("finish-whole"))
	add_tool_menu_item(SUBMODULE_RESTORE_WHOLE_MENU_LABEL, _confirm_partial_submodule_step.bind("restore-whole"))
	add_tool_menu_item(SUBMODULE_REWIND_MENU_LABEL, _confirm_partial_submodule_step.bind("rewind"))
	add_tool_menu_item(SUBMODULE_RESTORE_INDEX_MENU_LABEL, _confirm_partial_submodule_step.bind("restore-index"))
	add_tool_menu_item(SUBMODULE_FINISH_INDEX_MENU_LABEL, _confirm_partial_submodule_step.bind("finish-index"))
	add_tool_menu_item(SUBMODULE_REPAIR_INDEX_MENU_LABEL, _confirm_partial_submodule_step.bind("repair-index"))
	add_tool_menu_item(SUBMODULE_RECOVER_SHARED_INDEX_MENU_LABEL, _confirm_partial_submodule_step.bind("recover-shared-index"))
	add_tool_menu_item(SUBMODULE_RESTORE_SHARED_INDEX_BACKUP_LABEL, _open_submodule_shared_backup)
	add_tool_menu_item(SUBMODULE_RECOVER_DIRECTORY_MENU_LABEL, _confirm_partial_submodule_step.bind("recover-target-directory"))
	add_tool_menu_item(SUBMODULE_RECOVER_ORIGINAL_DIRECTORY_MENU_LABEL, _confirm_partial_submodule_step.bind("recover-original-directory"))
	add_tool_menu_item(SUBMODULE_RECOVER_ORIGINAL_FILE_MENU_LABEL, _confirm_partial_submodule_step.bind("recover-original-file"))
	add_tool_menu_item(SUBMODULE_REWIND_FILE_MENU_LABEL, _confirm_partial_submodule_step.bind("complete-original-file"))
	add_tool_menu_item(SUBMODULE_COMPLETE_FILE_MENU_LABEL, _confirm_partial_submodule_step.bind("complete-target-file"))
	add_tool_menu_item(SUBMODULE_RECOVER_FILE_MENU_LABEL, _confirm_partial_submodule_step.bind("recover-target-file"))
	add_tool_menu_item(SUBMODULE_FIND_RETAINED_MENU_LABEL, _open_submodule_retained_lookup)
	add_tool_menu_item(SUBMODULE_EXPORT_RETAINED_MENU_LABEL, _open_submodule_retained_exchange)
	add_tool_menu_item(SUBMODULE_EXPORT_MIXED_MENU_LABEL, _open_submodule_mixed_export)
	_submodule_plan = SubmodulePlan.restore(EditorInterface.get_editor_settings())
	for entry: Dictionary in _submodule_plan.get("entries", []):
		_submodule_plan_paths.append(entry["path"])


func _exit_tree() -> void:
	remove_tool_menu_item(MENU_LABEL)
	remove_tool_menu_item(BRANCH_MENU_LABEL)
	remove_tool_menu_item(TRACKER_MENU_LABEL)
	remove_tool_menu_item(APPLY_TRACKER_MENU_LABEL)
	remove_tool_menu_item(APPLY_FILE_MENU_LABEL)
	remove_tool_menu_item(APPLY_EXPANDED_FILE_MENU_LABEL)
	remove_tool_menu_item(APPLY_LARGER_FILE_MENU_LABEL)
	remove_tool_menu_item(RECOVERY_MENU_LABEL)
	remove_tool_menu_item(EXPORT_MENU_LABEL)
	remove_tool_menu_item(RETIRE_MENU_LABEL)
	remove_tool_menu_item(PENDING_MENU_LABEL)
	remove_tool_menu_item(SUBMODULE_PREFLIGHT_MENU_LABEL)
	remove_tool_menu_item(SUBMODULE_PLAN_MENU_LABEL)
	remove_tool_menu_item(SUBMODULE_PROGRESS_MENU_LABEL)
	remove_tool_menu_item(SUBMODULE_STEP_MENU_LABEL)
	remove_tool_menu_item(SUBMODULE_RESUME_MENU_LABEL)
	remove_tool_menu_item(SUBMODULE_RECORD_MENU_LABEL)
	remove_tool_menu_item(SUBMODULE_RECEIPT_MENU_LABEL)
	remove_tool_menu_item(SUBMODULE_RETRY_MENU_LABEL)
	remove_tool_menu_item(SUBMODULE_CONTINUE_MENU_LABEL)
	remove_tool_menu_item(SUBMODULE_GROUP_ROLLBACK_MENU_LABEL)
	remove_tool_menu_item(SUBMODULE_GROUP_ROLLBACK_ALL_MENU_LABEL)
	remove_tool_menu_item(SUBMODULE_GROUP_APPLY_MENU_LABEL)
	remove_tool_menu_item(SUBMODULE_GROUP_CONTINUE_ALL_MENU_LABEL)
	remove_tool_menu_item(SUBMODULE_ROLLBACK_MENU_LABEL)
	remove_tool_menu_item(SUBMODULE_FINISH_MENU_LABEL)
	remove_tool_menu_item(SUBMODULE_FINISH_WHOLE_MENU_LABEL)
	remove_tool_menu_item(SUBMODULE_RESTORE_WHOLE_MENU_LABEL)
	remove_tool_menu_item(SUBMODULE_REWIND_MENU_LABEL)
	remove_tool_menu_item(SUBMODULE_RESTORE_INDEX_MENU_LABEL)
	remove_tool_menu_item(SUBMODULE_FINISH_INDEX_MENU_LABEL)
	remove_tool_menu_item(SUBMODULE_REPAIR_INDEX_MENU_LABEL)
	remove_tool_menu_item(SUBMODULE_RECOVER_SHARED_INDEX_MENU_LABEL)
	remove_tool_menu_item(SUBMODULE_RESTORE_SHARED_INDEX_BACKUP_LABEL)
	remove_tool_menu_item(SUBMODULE_RECOVER_DIRECTORY_MENU_LABEL)
	remove_tool_menu_item(SUBMODULE_RECOVER_ORIGINAL_DIRECTORY_MENU_LABEL)
	remove_tool_menu_item(SUBMODULE_RECOVER_ORIGINAL_FILE_MENU_LABEL)
	remove_tool_menu_item(SUBMODULE_REWIND_FILE_MENU_LABEL)
	remove_tool_menu_item(SUBMODULE_COMPLETE_FILE_MENU_LABEL)
	remove_tool_menu_item(SUBMODULE_RECOVER_FILE_MENU_LABEL)
	remove_tool_menu_item(SUBMODULE_FIND_RETAINED_MENU_LABEL)
	remove_tool_menu_item(SUBMODULE_EXPORT_RETAINED_MENU_LABEL)
	remove_tool_menu_item(SUBMODULE_EXPORT_MIXED_MENU_LABEL)
	_submodule_step.clear()
	_submodule_export_snapshot.clear()
	if is_instance_valid(_submodule_retained_lookup):
		_submodule_retained_lookup.free()
		_submodule_retained_lookup = null
		_submodule_retained_lookup_input = null
	if is_instance_valid(_submodule_retained_dialog):
		_submodule_retained_dialog.free()
		_submodule_retained_dialog = null
		_submodule_retained_choice = null
		_submodule_retained_directory = null
	_submodule_retained_receipt = ""
	if is_instance_valid(_submodule_export_dialog):
		_submodule_export_dialog.free()
		_submodule_export_dialog = null
	if is_instance_valid(_submodule_step_dialog):
		_submodule_step_dialog.free()
		_submodule_step_dialog = null
		_submodule_step_paths = null
	if is_instance_valid(_submodule_shared_backup_dialog):
		_submodule_shared_backup_dialog.free()
		_submodule_shared_backup_dialog = null
		_submodule_shared_backup_path = null
	_submodule_plan_inspected = false
	_submodule_plan.clear()
	_submodule_plan_paths.clear()
	if is_instance_valid(_submodule_dialog):
		_submodule_dialog.free()
		_submodule_dialog = null
		_submodule_paths = null
		_submodule_authorized_source = null
	_inspected_pending.clear()
	_pending_snapshot.clear()
	if is_instance_valid(_pending_dialog):
		_pending_dialog.free()
		_pending_dialog = null
		_pending_choice = null
	_retire_snapshot.clear()
	if is_instance_valid(_retire_dialog):
		_retire_dialog.free()
		_retire_dialog = null
	_inspected_archive.clear()
	if is_instance_valid(_export_dialog):
		_export_dialog.free()
		_export_dialog = null
		_export_selection = null
		_export_directory = null
	if is_instance_valid(_recovery_dialog):
		_recovery_dialog.free()
		_recovery_dialog = null
		_recovery_mode = null
		_recovery_id = null
	_file_snapshot.clear()
	_file_confirmation.clear()
	if is_instance_valid(_file_dialog):
		_file_dialog.free()
		_file_dialog = null
		_file_paths = null
	_tracker_snapshot.clear()
	if is_instance_valid(_apply_dialog):
		_apply_dialog.free()
		_apply_dialog = null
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
	# TextEdit drops carriage returns, which would hide CRLF-only changes.
	var escape_rows := _diff_contains_carriage_returns(hunks)
	if escape_rows:
		rows.append(CARRIAGE_RETURN_LEGEND)
	var old_unterminated: int = diff.get("old_unterminated_line", 0)
	var new_unterminated: int = diff.get("new_unterminated_line", 0)
	for hunk: Dictionary in hunks:
		rows.append("@@ -%d,%d +%d,%d @@" % [hunk["old_start"], hunk["old_lines"], hunk["new_start"], hunk["new_lines"]])
		for line: Dictionary in hunk["diff_lines"]:
			var content := str(line["content"])
			if escape_rows:
				content = _escape_diff_text(content)
			rows.append(str(line["status"]) + content)
			if line["old_line_no"] == old_unterminated or line["new_line_no"] == new_unterminated:
				rows.append("\\ No newline at end of file")
	_show_result("\n".join(rows))


func _escape_diff_text(text: String) -> String:
	return text.replace("\\", "\\\\").replace("\r", "\\r")


func _escape_patch_content(patch: String) -> String:
	var rows := patch.split("\n")
	var in_hunk := false
	for index in rows.size():
		var line := rows[index]
		if line.begins_with("diff --git "):
			in_hunk = false
		elif line.begins_with("@@ "):
			in_hunk = true
		elif in_hunk and (line.begins_with(" ") or line.begins_with("+") or line.begins_with("-")):
			rows[index] = _escape_diff_text(line)
	return "\n".join(rows)


func _diff_contains_carriage_returns(hunks: Array) -> bool:
	for hunk: Dictionary in hunks:
		for line: Dictionary in hunk["diff_lines"]:
			if "\r" in String(line["content"]):
				return true
	return false


func _open_branch_dialog() -> void:
	_open_revision_dialog(false)


func _open_tracker_dialog() -> void:
	_tracker_snapshot.clear()
	_file_snapshot.clear()
	_cancel_file_pull()
	if is_instance_valid(_file_dialog):
		_file_dialog.hide()
	if is_instance_valid(_apply_dialog):
		_apply_dialog.hide()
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
		var snapshot := PackedStringArray([
			comparison["branch"], comparison["tracker"], comparison["current"], comparison["target"],
		])
		if comparison["relation"] == "same-tree":
			_tracker_snapshot = snapshot
		elif comparison["relation"] == "fast-forward":
			_file_snapshot = snapshot
	var patch: String = comparison["patch"]
	if "\r" in patch:
		heading += "\n" + CARRIAGE_RETURN_LEGEND
		patch = _escape_patch_content(patch)
	if comparison.get("patch_omitted", false):
		heading += "\nThe patch is unavailable within the preview limits."
		if comparison.get("relation", "") == "fast-forward":
			heading += " The Apply menu verifies the exact file set separately."
		_show_result(heading)
	else:
		_show_result(heading + "\n" + (patch if not patch.is_empty() else "The committed trees match."))

func _confirm_same_tree_pull() -> void:
	if _tracker_snapshot.is_empty():
		_show_result("Preview a tracker that advances the current branch without changing the committed tree first.")
		return
	if not is_instance_valid(_apply_dialog):
		_apply_dialog = ConfirmationDialog.new()
		_apply_dialog.name = &"KotlinGitApplySameTree"
		_apply_dialog.title = APPLY_TRACKER_MENU_LABEL
		_apply_dialog.ok_button_text = "Advance Branch"
		_apply_dialog.confirmed.connect(_apply_same_tree_pull)
		EditorInterface.get_base_control().add_child(_apply_dialog)
	_apply_dialog.dialog_text = "Advance %s to the previewed %s? Working files and the index stay in place.\n\n%s\n→ %s" % [
		_tracker_snapshot[0], _tracker_snapshot[1], _tracker_snapshot[2], _tracker_snapshot[3],
	]
	_apply_dialog.popup_centered()


func _apply_same_tree_pull() -> void:
	if _tracker_snapshot.is_empty():
		return
	var snapshot := "\n".join(_tracker_snapshot)
	_tracker_snapshot.clear()
	var adapter := _git_adapter(&"apply_linked_same_tree_preview")
	if adapter == null:
		_show_result("Kotlin Git linked Pull is unavailable in this editor.")
		return
	var applied: bool = adapter.call(&"apply_linked_same_tree_preview", snapshot)
	adapter.free()
	_show_result("Advanced the linked branch to the previewed commit. Working files and the index stayed in place."
		if applied else "Git could not apply the previewed Pull. Check the write grants and preview the tracker again.")


func _confirm_file_pull(file_set: LinkedPull.FileSet) -> void:
	_cancel_file_pull()
	if is_instance_valid(_file_dialog):
		_file_dialog.hide()
	if _file_snapshot.is_empty():
		_show_result("Preview a tracker that fast-forwards and changes the committed tree first.")
		return
	_file_confirmation = LinkedPull.inspect(_file_snapshot, file_set)
	if not _file_confirmation.has("digest"):
		_show_result(_file_confirmation["reason"])
		_cancel_file_pull()
		return
	if not is_instance_valid(_file_dialog):
		_file_dialog = ConfirmationDialog.new()
		_file_dialog.name = &"KotlinGitApplyFile"
		_file_dialog.ok_button_text = "Apply Verified Changes"
		_file_paths = TextEdit.new()
		_file_paths.name = &"KotlinGitApplyPaths"
		_file_paths.editable = false
		_file_paths.custom_minimum_size = Vector2(360, 130)
		_file_dialog.add_child(_file_paths)
		_file_dialog.confirmed.connect(_apply_file_pull)
		_file_dialog.canceled.connect(_cancel_file_pull)
		EditorInterface.get_base_control().add_child(_file_dialog)
	match file_set:
		LinkedPull.FileSet.LARGER:
			_file_dialog.title = APPLY_LARGER_FILE_MENU_LABEL
		LinkedPull.FileSet.EXPANDED:
			_file_dialog.title = APPLY_EXPANDED_FILE_MENU_LABEL
		_:
			_file_dialog.title = APPLY_FILE_MENU_LABEL
	var paths: PackedStringArray = _file_confirmation["paths"]
	_file_paths.text = "\n".join(_file_confirmation["operations"])
	var selection := paths[0] if paths.size() == 1 else "%d files" % paths.size()
	_file_dialog.dialog_text = "Apply changes to %s and advance %s? The recovery archive keeps the original files.\n\n%s\n→ %s" % [
		selection, _file_snapshot[0], _file_snapshot[2], _file_snapshot[3],
	]
	var directory_notice: String = _file_confirmation["directory_notice"]
	if not directory_notice.is_empty():
		_file_dialog.dialog_text += "\n" + directory_notice
	_file_dialog.popup_centered()


func _cancel_file_pull() -> void:
	_file_confirmation.clear()


func _apply_file_pull() -> void:
	if _file_confirmation.is_empty():
		return
	var result := LinkedPull.apply(_file_confirmation)
	var paths: PackedStringArray = _file_confirmation["paths"]
	_cancel_file_pull()
	_file_snapshot.clear()
	if not result.get("applied", false):
		_show_result(result["reason"])
		return
	_show_result("Applied verified linked Pull to %d file(s). The original files are retained in the recovery archive.\n%s"
		% [paths.size(), "\n".join(paths)] + ("\n" + result.refresh_warning if result.has("refresh_warning") else ""))
	EditorInterface.get_resource_filesystem().scan()


func _open_recovery_dialog() -> void:
	_inspected_archive.clear()
	_inspected_pending.clear()
	_pending_snapshot.clear()
	if is_instance_valid(_pending_dialog):
		_pending_dialog.hide()
	_retire_snapshot.clear()
	if is_instance_valid(_retire_dialog):
		_retire_dialog.hide()
	if is_instance_valid(_export_dialog):
		_export_dialog.hide()
	if not is_instance_valid(_recovery_dialog):
		_recovery_dialog = ConfirmationDialog.new()
		_recovery_dialog.name = &"KotlinGitPullRecovery"
		_recovery_dialog.title = RECOVERY_MENU_LABEL
		_recovery_dialog.dialog_text = "Choose the recovery record to inspect."
		_recovery_dialog.ok_button_text = "Inspect"
		var choices := VBoxContainer.new()
		choices.custom_minimum_size.x = 360
		_recovery_dialog.add_child(choices)
		_recovery_mode = OptionButton.new()
		_recovery_mode.name = &"KotlinGitPullRecoveryMode"
		for label in ["Pending status", "Pending original files", "Completed archive", "Rolled-back archive",
				"Archive history", "Exact historical archive", "Pending publication receipt"]:
			_recovery_mode.add_item(label)
		_recovery_mode.item_selected.connect(_set_recovery_mode)
		choices.add_child(_recovery_mode)
		_recovery_id = LineEdit.new()
		_recovery_id.name = &"KotlinGitPullRecoveryArchive"
		_recovery_id.placeholder_text = "Exact archive ID"
		_recovery_id.max_length = 76
		choices.add_child(_recovery_id)
		_set_recovery_mode(0)
		_recovery_dialog.confirmed.connect(_inspect_recovery)
		EditorInterface.get_base_control().add_child(_recovery_dialog)
	_recovery_dialog.popup_centered()


func _set_recovery_mode(mode: int) -> void:
	_recovery_id.visible = mode == 5


func _inspect_recovery() -> void:
	var report := LinkedPull.recovery(_recovery_mode.selected, _recovery_id.text)
	_inspected_pending.clear()
	if report.get("state") in ["pending", "published", "archive-published"] and report.get("operation") is Dictionary:
		_inspected_pending = report["operation"].duplicate(true)
	_inspected_archive.clear()
	if (report.get("state") in ["sealed", "historical"] and report.has("archive_id")) \
		or (report.get("state") == "pending-preimages" and report.has("operation_id")):
		_inspected_archive = report.duplicate(true)
	var header := "Linked Pull Recovery · " + _recovery_mode.get_item_text(_recovery_mode.selected)
	if report.has("reason"):
		_show_result(header + "\n" + str(report["reason"]))
	else:
		_show_result(header + "\n" + JSON.stringify(report, "  "))


func _open_archive_export() -> void:
	if _inspected_archive.is_empty():
		_show_result("Inspect a completed, rolled-back or exact historical archive, or verified pending originals first.")
		return
	if not is_instance_valid(_export_dialog):
		_export_dialog = ConfirmationDialog.new()
		_export_dialog.name = &"KotlinGitPullExport"
		_export_dialog.title = EXPORT_MENU_LABEL
		_export_dialog.ok_button_text = "Export Copy"
		var fields := VBoxContainer.new()
		fields.custom_minimum_size.x = 420
		_export_dialog.add_child(fields)
		_export_selection = OptionButton.new()
		_export_selection.name = &"KotlinGitPullExportSelection"
		fields.add_child(_export_selection)
		_export_directory = LineEdit.new()
		_export_directory.name = &"KotlinGitPullExportDirectory"
		_export_directory.placeholder_text = "Absolute path to a private directory outside Git"
		fields.add_child(_export_directory)
		_export_dialog.confirmed.connect(_export_archive)
		EditorInterface.get_base_control().add_child(_export_dialog)
	var files: Dictionary = _inspected_archive.get("files", {})
	var paths := files.keys()
	paths.sort()
	_export_selection.clear()
	var pending: bool = _inspected_archive.get("state") == "pending-preimages"
	var can_bundle: bool = paths.size() > 1 or (paths.size() == 1 and "/" in str(paths[0]))
	if pending:
		can_bundle = _inspected_archive.get("bundle_available") == true
	if can_bundle:
		_export_selection.add_item("All retained files as ZIP")
		_export_selection.set_item_metadata(0, {"bundle": true, "path": ""})
	for path: String in paths:
		var index := _export_selection.item_count
		_export_selection.add_item(path)
		_export_selection.set_item_metadata(index, {"bundle": false, "path": path})
	if paths.is_empty() and not pending:
		_export_selection.add_item("Retained file")
		_export_selection.set_item_metadata(0, {"bundle": false, "path": ""})
	if not pending or _inspected_archive.get("index_available") == true:
		var index := _export_selection.item_count
		_export_selection.add_item("Retained Git index")
		_export_selection.set_item_metadata(index, {"bundle": false, "path": "", "index": true})
	_export_selection.select(0)
	_export_directory.clear()
	if pending:
		_export_dialog.dialog_text = "Copy parked originals from pending journal %s. Existing output files stay in place." \
			% _inspected_archive["operation_id"]
	else:
		_export_dialog.dialog_text = "Copy from archive %s. Existing output files stay in place." % _inspected_archive["archive_id"]
	_export_dialog.popup_centered()


func _export_archive() -> void:
	if _inspected_archive.is_empty() or _export_selection.selected < 0:
		return
	var choice: Dictionary = _export_selection.get_selected_metadata()
	var result := LinkedPull.export_archive(_inspected_archive, _export_directory.text,
		choice["path"], choice["bundle"], choice.get("index", false))
	var artifact: String = result.get("bundle", result.get("copy", ""))
	if artifact.is_empty():
		_show_result("Linked Pull export refused.\n" + str(result.get("reason", "The tool returned no artifact.")))
		return
	_show_result("Linked Pull export complete.\n%s\nSHA-256 %s" % [
		artifact, result.get("bundle_sha256", result.get("sha256", "")),
	])


func _confirm_archive_retirement() -> void:
	_retire_snapshot.clear()
	if is_instance_valid(_retire_dialog):
		_retire_dialog.hide()
	var report := LinkedPull.retire_archive(_inspected_archive)
	if report.get("state") != "ready" or report.get("archive_id") != _inspected_archive.get("archive_id"):
		_show_result(str(report.get("reason", "The active archive changed. Inspect the current record again.")))
		return
	_retire_snapshot = _inspected_archive.duplicate(true)
	if not is_instance_valid(_retire_dialog):
		_retire_dialog = ConfirmationDialog.new()
		_retire_dialog.name = &"KotlinGitPullRetire"
		_retire_dialog.title = RETIRE_MENU_LABEL
		_retire_dialog.ok_button_text = "Move to History"
		_retire_dialog.confirmed.connect(_retire_archive)
		_retire_dialog.canceled.connect(func() -> void: _retire_snapshot.clear())
		EditorInterface.get_base_control().add_child(_retire_dialog)
	_retire_dialog.dialog_text = "Move archive %s into recovery history? Its files will remain available there." % _retire_snapshot["archive_id"]
	_retire_dialog.popup_centered()


func _retire_archive() -> void:
	if _retire_snapshot.is_empty():
		return
	var archive_id: String = _retire_snapshot["archive_id"]
	var report := LinkedPull.retire_archive(_retire_snapshot, true)
	_retire_snapshot.clear()
	_inspected_archive.clear()
	if report.get("state") != "retired" or report.get("archive_id") != archive_id:
		_show_result("Linked Pull archive could not move to history.\n" + str(report.get("reason", "Inspect the active archive again.")))
		return
	_show_result("Moved linked Pull archive to history.\n" + archive_id)


func _confirm_pending_recovery() -> void:
	_pending_snapshot.clear()
	if is_instance_valid(_pending_dialog):
		_pending_dialog.hide()
	if _inspected_pending.is_empty():
		_show_result("Inspect the recoverable pending transaction first.")
		return
	if not LinkedPull.pending_action_available(_inspected_pending):
		_show_result("Close the affected file and resolve any open text tabs before recovering the transaction.")
		return
	_pending_snapshot = _inspected_pending.duplicate(true)
	if not is_instance_valid(_pending_dialog):
		_pending_dialog = ConfirmationDialog.new()
		_pending_dialog.name = &"KotlinGitPullPendingAction"
		_pending_dialog.title = PENDING_MENU_LABEL
		_pending_dialog.ok_button_text = "Apply Selected Recovery"
		var fields := VBoxContainer.new()
		fields.custom_minimum_size.x = 420
		_pending_dialog.add_child(fields)
		_pending_choice = OptionButton.new()
		_pending_choice.name = &"KotlinGitPullPendingActionMode"
		fields.add_child(_pending_choice)
		_pending_dialog.confirmed.connect(_recover_pending)
		_pending_dialog.canceled.connect(func() -> void: _pending_snapshot.clear())
		EditorInterface.get_base_control().add_child(_pending_dialog)
	var archive_only: bool = _pending_snapshot.get("state") == "archive-published"
	var published: bool = archive_only or _pending_snapshot.get("state") == "published"
	_pending_choice.clear()
	if archive_only:
		if _pending_snapshot.get("publication_evidence") == "reflogs":
			_pending_choice.add_item("Archive the publication verified by Git reflogs")
		else:
			_pending_choice.add_item("Archive the verified publication receipt")
	elif published:
		_pending_choice.add_item("Finalize the published fast-forward")
	else:
		_pending_choice.add_item("Roll back to the original state")
		_pending_choice.add_item("Resume the fast-forward")
	_pending_choice.select(0)
	var paths: Array = _pending_snapshot["files"]
	var action := "Archive" if archive_only else ("Finalize" if published else "Recover")
	_pending_dialog.dialog_text = "%s the inspected transaction for %d file(s).\n\n%s\n→ %s" % [
		action, paths.size(), _pending_snapshot["old"], _pending_snapshot["incoming"],
	]
	if archive_only and _pending_snapshot.get("owned_index_lock") == true:
		_pending_dialog.dialog_text += "\n\nRelease this journal's verified index lock."
	if _pending_snapshot.has("expected_tracker"):
		_pending_dialog.dialog_text += "\n\nVerified tracker: " + _pending_snapshot["expected_tracker"]
	_pending_dialog.popup_centered()


func _recover_pending() -> void:
	if _pending_snapshot.is_empty():
		return
	var archive_only: bool = _pending_snapshot.get("state") == "archive-published"
	var published: bool = archive_only or _pending_snapshot.get("state") == "published"
	var resume := not published and _pending_choice.selected == 1
	var result := LinkedPull.pending_action(_pending_snapshot, resume)
	_pending_snapshot.clear()
	_inspected_pending.clear()
	var expected := "finalized" if published else ("published" if resume else "rolled-back")
	if result.get("state") != expected:
		_show_result("Linked Pull recovery refused.\n" + str(result.get("reason", "Inspect the pending transaction again.")))
		return
	if published:
		var message := "Archived the verified linked Pull publication." if archive_only else "Finalized the published linked Pull."
		_show_result(message + " The working files remain in place.\n" + str(result["archive_id"]))
		return
	var message := "Resumed and completed the linked Pull." if resume else "Rolled back the linked Pull."
	if not resume and result.has("retained_directory"):
		message += "\nRetained checkout directory: " + str(result["retained_directory"])
	elif not resume and result.get("retained_directories") is Array:
		for directory: String in result["retained_directories"]:
			message += "\nRetained checkout directory: " + directory
	_show_result(message)
	EditorInterface.get_resource_filesystem().scan()


func _open_submodule_preflight(inspect_plan: bool = false) -> void:
	if not is_instance_valid(_submodule_dialog):
		_submodule_dialog = ConfirmationDialog.new()
		_submodule_dialog.name = &"KotlinGitSubmodulePreflight"
		_submodule_dialog.dialog_text = "Enter up to 16 project-relative submodule checkout paths, one per line."
		var fields := VBoxContainer.new()
		_submodule_dialog.add_child(fields)
		_submodule_paths = TextEdit.new()
		_submodule_paths.name = &"SubmodulePaths"
		_submodule_paths.custom_minimum_size = Vector2(420, 150)
		_submodule_paths.placeholder_text = "modules/terrain\nmodules/audio"
		fields.add_child(_submodule_paths)
		_submodule_authorized_source = CheckBox.new()
		_submodule_authorized_source.name = &"IncludeAuthorizedLocalBare"
		_submodule_authorized_source.text = "Include explicitly authorized remote sources"
		fields.add_child(_submodule_authorized_source)
		_submodule_dialog.confirmed.connect(_preflight_submodule_updates)
		EditorInterface.get_base_control().add_child(_submodule_dialog)
	_submodule_paths.clear()
	_submodule_plan_mode = inspect_plan
	_submodule_dialog.title = SUBMODULE_PLAN_MENU_LABEL if inspect_plan else SUBMODULE_PREFLIGHT_MENU_LABEL
	_submodule_dialog.ok_button_text = "Inspect Plan" if inspect_plan else "Preflight"
	_submodule_authorized_source.button_pressed = false
	_submodule_authorized_source.visible = not inspect_plan
	_submodule_dialog.popup_centered()


func _preflight_submodule_updates() -> void:
	var input := _submodule_paths.text
	if input.length() > (SUBMODULE_PATH_LIMIT + 1) * SUBMODULE_GROUP_LIMIT:
		_show_result("Enter at most 16 submodule paths of up to 1024 characters each.")
		return
	var paths := input.split("\n", false)
	if paths.is_empty() or paths.size() > SUBMODULE_GROUP_LIMIT:
		_show_result("Enter between 1 and 16 submodule paths.")
		return
	for path in paths:
		if path.length() > SUBMODULE_PATH_LIMIT:
			_show_result("Enter submodule paths of up to 1024 characters each.")
			return
	if _submodule_plan_mode:
		_inspect_submodule_plan(paths)
		return
	var include_source := _submodule_authorized_source.button_pressed
	var method := &"preflight_authorized_submodule_updates" if include_source else &"preflight_local_submodule_updates"
	var adapter := _git_adapter(method)
	if adapter == null:
		_show_result("Kotlin Git submodule preflight is unavailable in this editor.")
		return
	var ready: bool = adapter.call(method, paths)
	adapter.free()
	var message := "Git refused the selected submodule group."
	if ready:
		message = "%d local submodule checkouts passed preflight." % paths.size()
		if include_source:
			message = "%d submodule checkouts passed local or authorized-source preflight." % paths.size()
	_show_result(message + "\n" + "\n".join(paths))


func _read_submodule_plan(paths: PackedStringArray) -> Dictionary:
	var adapter := _git_adapter(&"inspect_local_submodule_update_plan")
	if adapter == null:
		return {}
	var plan: Dictionary = adapter.call(&"inspect_local_submodule_update_plan", paths)
	adapter.free()
	return plan


func _inspect_submodule_plan(paths: PackedStringArray) -> void:
	var plan := _read_submodule_plan(paths)
	if plan.is_empty():
		_show_result("Kotlin Git submodule plan inspection is unavailable in this editor.")
		return
	if not plan.get("ok", false):
		_show_result("Git could not verify a local update plan for the selected submodules.")
		return

	var rows := PackedStringArray(["Local submodule update plan"])
	if paths == _submodule_plan_paths and not _submodule_plan.is_empty():
		rows.append("Plan unchanged since the last inspection." if plan == _submodule_plan else "Plan changed since the last inspection.")
	for entry: Dictionary in plan["entries"]:
		var steps := str(entry["current"]) + " → " + str(entry["target"])
		rows.append(str(entry["path"]) + "\n" + steps)
	_submodule_plan_paths = paths
	_submodule_plan = plan
	_submodule_plan_inspected = true
	SubmodulePlan.store(EditorInterface.get_editor_settings(), plan)
	_show_result("\n".join(rows))


func _check_submodule_plan_progress() -> void:
	if _submodule_plan.is_empty():
		_show_result("Inspect a local Git submodule update plan first.")
		return
	var progress := SubmodulePlan.compare(_submodule_plan, _read_submodule_plan(_submodule_plan_paths))
	match progress["status"]:
		"ordered":
			_show_result("%d of %d pending submodules reached their target in plan order." % [
				progress["advanced"], progress["pending_at_inspection"],
			])
		"out-of-order":
			_show_result("Selected submodules reached their targets out of plan order.")
		_:
			_show_result("The selected submodule state could not be matched to the inspected plan.")


func _confirm_submodule_step(resuming: bool = false, recording: bool = false) -> void:
	_submodule_step.clear()
	if resuming and _submodule_plan.is_empty():
		_show_result("Inspect a local Git submodule update plan first.")
		return
	if not resuming and not _submodule_plan_inspected:
		_show_result("Inspect the local Git submodule update plan in this editor session first.")
		return
	var observed := _read_submodule_plan(_submodule_plan_paths)
	var progress := SubmodulePlan.compare(_submodule_plan, observed)
	if progress["status"] != "ordered":
		_show_result("Inspect the submodule plan again before applying another step.")
		return
	if resuming and progress["advanced"] == 0 and progress["pending_at_inspection"] > 0:
		_show_result("Inspect the plan in this session to start its first pending step.")
		return
	for entry: Dictionary in observed["entries"]:
		if entry["checked_out"]:
			continue
		_submodule_step = {"plan": observed, "paths": _submodule_plan_paths.duplicate(),
			"baseline": _submodule_plan.duplicate(true), "entry": entry, "resuming": resuming, "recording": recording}
		break
	if _submodule_step.is_empty():
		_show_result("Every selected submodule already matches its target.")
		return

	var title := SUBMODULE_RESUME_MENU_LABEL if resuming else SUBMODULE_STEP_MENU_LABEL
	if recording:
		title = SUBMODULE_RECORD_MENU_LABEL
	var instructions := "Update only this local submodule."
	if resuming:
		instructions = "Verified %d completed plan steps. Update only the next local submodule." % progress["advanced"]
	_open_submodule_step_dialog(title, instructions)


func _open_submodule_step_dialog(title: String, instructions: String, reverse: bool = false, details: String = "") -> void:
	if not is_instance_valid(_submodule_step_dialog):
		_submodule_step_dialog = ConfirmationDialog.new()
		_submodule_step_dialog.name = &"KotlinGitSubmodulePlanStep"
		_submodule_step_dialog.confirmed.connect(_apply_submodule_step)
		_submodule_step_dialog.canceled.connect(func(): _submodule_step.clear())
		_submodule_step_paths = TextEdit.new()
		_submodule_step_paths.name = &"KotlinGitSubmoduleStepPaths"
		_submodule_step_paths.editable = false
		_submodule_step_paths.custom_minimum_size = Vector2(540, 200)
		_submodule_step_dialog.add_child(_submodule_step_paths)
		EditorInterface.get_base_control().add_child(_submodule_step_dialog)
	var entry: Dictionary = _submodule_step["entry"]
	_submodule_step_dialog.title = title
	_submodule_step_dialog.ok_button_text = "Restore Original Checkout" if reverse else "Apply One Step"
	var from: String = entry["target"] if reverse else entry["current"]
	var to: String = entry["current"] if reverse else entry["target"]
	_submodule_step_paths.text = details
	_submodule_step_paths.visible = not details.is_empty()
	_submodule_step_dialog.dialog_text = "%s\n%s\n%s → %s" % [instructions, entry["path"], from, to] if details.is_empty() else instructions
	_submodule_step_dialog.popup_centered()


func _apply_submodule_step() -> void:
	var step := _submodule_step
	_submodule_step = {}
	if step.is_empty():
		return
	if step.has("all_group_steps"):
		_apply_all_recorded_group_rollback(step)
		return
	if step.has("group_updates"):
		_apply_reviewed_submodule_updates(step)
		return
	var receipt: String = step.get("recovery", "")
	var paths: PackedStringArray = step["paths"]
	var reverse: bool = step.get("reverse", false)
	var recorded_plan: Dictionary = step.get("recorded_plan", step["plan"])
	if receipt.is_empty():
		if (not step["resuming"] and not _submodule_plan_inspected) or paths != _submodule_plan_paths \
				or step["baseline"] != _submodule_plan:
			_show_result("The submodule plan changed after confirmation opened. Inspect it again.")
			return
	else:
		var latest: Dictionary
		if step.has("group_tip"):
			latest = LinkedPull.recorded_group_rollback(_read_submodule_plan(paths))
			if latest.get("state") != "ready" or latest.get("tip") != step["group_tip"]:
				_show_result("The recorded submodule group changed after confirmation opened.")
				return
		else:
			latest = _verified_submodule_step_receipt()
		if latest.get("record", "") != receipt or latest.get("plan") != recorded_plan:
			_show_result("The submodule recovery record changed after confirmation opened.")
			return
	if step.has("partial_index"):
		var mode: String = step["partial_mode"]
		var action: Dictionary = SUBMODULE_PARTIAL_ACTIONS[mode]
		var result := LinkedPull.partial_submodule_step(receipt, mode, step["partial_index"], step.get("shared_index_backup", ""))
		if result.get("state") == action["state"]:
			if mode in ["finish-whole", "restore-whole"]:
				if result.get("archive") != step["index_archive"] or int(result.get("entries", 0)) != step["index_entries"]:
					_show_result(action["refusal"] + "The index custody differs from the confirmed record.")
					return
				_show_result(action["success"] + str(step["entry"]["path"]) + "\nOriginal index copy: " + result["archive"]
					+ "\nRecovery record: " + receipt)
				return
			if mode == "recover-shared-index":
				if result.get("shard") != step["shared_index"] or result.get("sha256") != step["shared_index_digest"]:
					_show_result(action["refusal"] + "The recovery report differs from the confirmed shard.")
					return
				_show_result(action["success"] + str(step["entry"]["path"]) + "\nShared index: " + step["shared_index"]
					+ "\nSHA-256: " + step["shared_index_digest"] + "\nRecovery record: " + receipt)
				return
			var file: String = result.get("file", "")
			if not file.is_empty():
				var retained: String = result.get("retained", "")
				var detail := "" if retained.is_empty() else "\nRetained %s: %s" % [result.get("retained_side", "original"), retained]
				var remaining := int(result.get("remaining", 0))
				if remaining > 0:
					if result.get("structural", false):
						detail += "\n%d verified file/directory replacements remain." % remaining
					else:
						detail += "\n1 verified file remains." if remaining == 1 else "\n%d verified files remain." % remaining
					detail += " Run this action again to review it."
				elif int(result.get("remaining_regular", 0)) > 0:
					detail += "\nRun this action again to review the next verified ordinary file."
				var missing_count := int(result.get("remaining_missing", 0))
				if result.has("remaining_directories"):
					detail += _missing_directory_follow_up(result, mode)
				elif missing_count > 0:
					detail += "\nOne verified missing file remains." if missing_count == 1 else "\n%d verified missing files remain." % missing_count
					detail += " Run this action again to review it."
				var exchange_count := int(result.get("pending_exchange", 0))
				if exchange_count > 0:
					var next := SUBMODULE_REWIND_FILE_MENU_LABEL if mode in ["recover-original-file", "recover-original-directory"] else SUBMODULE_COMPLETE_FILE_MENU_LABEL
					detail += "\nOne verified file still needs exchanging." if exchange_count == 1 else "\n%d verified files still need exchanging." % exchange_count
					detail += " Run " + next + "."
				detail += _missing_structural_follow_up(result, mode)
				if result.get("split_index_preserved", false):
					detail += "\nVerified split staging stayed unchanged."
				var success: String = action["success"]
				if result.get("structural", false):
					success = "Restored the recorded original layout in " if mode == "complete-original-file" else "Completed the recorded target layout in "
				_show_result(success + str(step["entry"]["path"]) + "/" + file + "\nRecovery record: " + receipt + detail)
				return
			var detail := "\nThe shared index stayed in place." if result.get("split_index_preserved", false) else ""
			_show_result(action["success"] + str(step["entry"]["path"]) + "\nRecovery record: " + receipt + detail)
		else:
			_show_result(action["refusal"] + str(result.get("reason", "")))
		return
	if _read_submodule_plan(paths) != step["plan"]:
		_show_result("The submodule plan changed after confirmation opened. Inspect it again.")
		return
	if step.get("recording", false):
		var recorded := LinkedPull.submodule_step_receipt(step["plan"], receipt)
		receipt = recorded.get("record", "")
		if receipt.length() != 64 or not receipt.is_valid_hex_number(false):
			_show_result("Git could not save the submodule recovery record. " + str(recorded.get("reason", "")))
			return
		var checkpoint := _verified_submodule_step_receipt()
		if checkpoint.get("record", "") != receipt or checkpoint.get("plan") != step["plan"] \
				or _read_submodule_plan(paths) != step["plan"]:
			_show_result("The submodule plan or latest record changed after its recovery record was saved.")
			return

	var entry: Dictionary = step["entry"]
	var witness := _recorded_submodule_witness(entry, recorded_plan)
	var method := &"rollback_recorded_local_submodule_step" if reverse else &"apply_planned_local_submodule_step"
	var adapter := _git_adapter(method)
	if adapter == null:
		_show_result("Kotlin Git planned submodule updates are unavailable in this editor.")
		return
	var applied: bool = adapter.call(method, witness)
	adapter.free()
	var message: String
	if reverse:
		message = "Restored the original submodule checkout: " + str(entry["path"]) if applied \
			else "Git refused to restore the original submodule checkout."
	else:
		message = "Updated the planned submodule: " + str(entry["path"]) if applied \
			else "Git refused the planned submodule update. Inspect the plan again."
	if not receipt.is_empty():
		message += "\nRecovery record: " + receipt
	_show_result(message)


func _recorded_submodule_witness(entry: Dictionary, recorded_plan: Dictionary) -> PackedStringArray:
	var leaf: Dictionary = entry["checkout"]
	var metadata: Dictionary = leaf["metadata"]
	return PackedStringArray([
		entry["path"], entry["current"], entry["target"], recorded_plan["root"]["commit"],
		entry["parent"]["metadata"]["index"], leaf["checkout_identity"], leaf["administration_identity"],
		metadata["HEAD"], metadata["index"], metadata["config"],
	])


func _verified_submodule_step_receipt() -> Dictionary:
	var receipt := LinkedPull.submodule_step_receipt()
	var baseline: Variant = receipt.get("plan")
	var identifier: String = receipt.get("record", "")
	if identifier.length() != 64 or not identifier.is_valid_hex_number(false) or not SubmodulePlan._valid_stored_plan(baseline):
		return {"reason": "Git could not read a verified submodule recovery record. " + str(receipt.get("reason", ""))}
	var paths := PackedStringArray()
	var selected := {}
	for entry: Dictionary in baseline["entries"]:
		paths.append(entry["path"])
		if selected.is_empty() and not entry["checked_out"]:
			selected = entry
	if selected.is_empty():
		return {"reason": "The submodule recovery record has no pending step."}
	var chain: Variant = receipt.get("chain")
	if not chain is Array or chain.is_empty() or chain.size() > 16 or chain.back() != identifier:
		return {"reason": "Git could not read a verified submodule recovery record."}
	for member: Variant in chain:
		if not member is String or member.length() != 64 or not member.is_valid_hex_number(false):
			return {"reason": "Git could not read a verified submodule recovery record."}
	return {"record": identifier, "plan": baseline, "paths": paths, "entry": selected, "chain": PackedStringArray(chain)}


func _inspect_submodule_step_receipt() -> void:
	var receipt := _verified_submodule_step_receipt()
	if receipt.has("reason"):
		_show_result(receipt["reason"])
		return
	var progress := SubmodulePlan.compare(receipt["plan"], _read_submodule_plan(receipt["paths"]))
	var message := "The current state does not match the recorded submodule step."
	if progress["status"] == "ordered":
		if progress["advanced"] == 0:
			message = "The checkout still matches the state before the recorded submodule step."
		elif progress["advanced"] == 1:
			message = "The checkout matches the target of the recorded submodule step."
	var history: PackedStringArray = receipt["chain"]
	if history.size() > 1:
		message += "\nRecorded group checkpoints (%d):\n%s" % [history.size(), "\n".join(history)]
	_show_result(message + "\n" + str(receipt["entry"]["path"]) + "\nRecovery record: " + str(receipt["record"]))


func _confirm_recorded_submodule_continuation() -> void:
	_submodule_step.clear()
	var receipt := _verified_submodule_step_receipt()
	if receipt.has("reason"):
		_show_result(receipt["reason"])
		return
	var current := _read_submodule_plan(receipt["paths"])
	var progress := SubmodulePlan.compare(receipt["plan"], current)
	if progress["status"] != "ordered" or progress["advanced"] != 1:
		_show_result("The current state does not match a completed recorded submodule step.")
		return
	for entry: Dictionary in current["entries"]:
		if entry["checked_out"]:
			continue
		_submodule_step = {"plan": current, "paths": receipt["paths"], "entry": entry,
			"recorded_plan": receipt["plan"], "recovery": receipt["record"], "recording": true}
		_open_submodule_step_dialog(SUBMODULE_CONTINUE_MENU_LABEL,
			"Save a new recovery checkpoint and update only the next local submodule.\nPrevious record: " + str(receipt["record"]))
		return
	_show_result("Every recorded submodule already matches its target.")


func _confirm_recorded_submodule_step() -> void:
	_submodule_step.clear()
	var receipt := _verified_submodule_step_receipt()
	if receipt.has("reason"):
		_show_result(receipt["reason"])
		return
	var current := _read_submodule_plan(receipt["paths"])
	if current != receipt["plan"]:
		var progress := SubmodulePlan.compare(receipt["plan"], current)
		if progress["status"] == "ordered" and progress["advanced"] == 1:
			_show_result("The recorded submodule step already matches its target.")
		else:
			_show_result("The current state does not match the state before the recorded submodule step.")
		return
	_submodule_step = {"plan": current, "paths": receipt["paths"], "entry": receipt["entry"], "recovery": receipt["record"]}
	_open_submodule_step_dialog(SUBMODULE_RETRY_MENU_LABEL,
		"Retry the recorded submodule update.\nRecovery record: " + str(receipt["record"]))


func _confirm_all_submodule_updates(resuming: bool = false) -> void:
	_submodule_step.clear()
	var paths := _submodule_plan_paths
	var baseline := _submodule_plan
	var previous := ""
	if resuming:
		var saved := _verified_submodule_step_receipt()
		if saved.has("reason"):
			_show_result(saved["reason"])
			return
		paths = saved["paths"]
		baseline = saved["plan"]
		previous = saved["record"]
	elif not _submodule_plan_inspected:
		_show_result("Inspect the local Git submodule update plan in this editor session first.")
		return
	if paths.size() < 2:
		_show_result("Select at least two submodules for a verified group.")
		return
	var current := _read_submodule_plan(paths)
	var progress := SubmodulePlan.compare(baseline, current)
	var advanced := int(progress.get("advanced", -1))
	if progress["status"] != "ordered" or (advanced > 1 if resuming else current != baseline):
		_show_result("The submodule state differs from the verified group. Inspect it again.")
		return
	var tip := LinkedPull.submodule_group_tip(current if resuming else {})
	if not tip.get("tip") is String or (resuming and tip["tip"] != previous):
		_show_result("Git could not verify the current recovery record. " + str(tip.get("reason", "")))
		return
	var entries: Array[Dictionary] = []
	var descriptions := PackedStringArray()
	for entry: Dictionary in current["entries"]:
		if not entry["checked_out"]:
			entries.append(entry)
			descriptions.append("%s\n%s → %s" % [entry["path"], entry["current"], entry["target"]])
	if entries.is_empty():
		_show_result("Every recorded submodule already matches its target.")
		return
	var reuse_checkpoint := resuming and advanced == 0
	if not LinkedPull.submodule_group_receipt_fits(current):
		_show_result("The submodule plan exceeds the 32 KiB chained recovery record limit.")
		return
	if not _group_receipts_fit(tip, entries.size() - int(reuse_checkpoint), resuming):
		_show_result("The recovery record store cannot hold every reviewed checkpoint.")
		return
	_submodule_step = {"paths": paths.duplicate(), "plan": current, "entry": entries[0], "group_updates": entries,
		"group_tip": tip["tip"], "previous": previous, "reuse_checkpoint": reuse_checkpoint, "resuming": resuming}
	var instructions := "Apply these local Git updates in the reviewed order. Each checkout has a recovery checkpoint. After interruption, reopen Continue Verified Local Submodule Group."
	if resuming:
		instructions += "\nRecovery record: " + previous
	_open_submodule_step_dialog(SUBMODULE_GROUP_CONTINUE_ALL_MENU_LABEL if resuming else SUBMODULE_GROUP_APPLY_MENU_LABEL,
		instructions, false, "\n\n".join(descriptions))
	_submodule_step_dialog.ok_button_text = "Apply Verified Group"


func _group_receipts_fit(tip: Dictionary, checkpoints: int, resuming: bool) -> bool:
	var chain_capacity := "chain_available" if resuming else "chain_limit"
	return int(tip.get("available", -1)) >= checkpoints and int(tip.get(chain_capacity, -1)) >= checkpoints


func _apply_reviewed_submodule_updates(step: Dictionary) -> void:
	var paths: PackedStringArray = step["paths"]
	var current: Dictionary = step["plan"]
	var updates: Array = step["group_updates"]
	var previous: String = step["previous"]
	var expected_tip: String = step["group_tip"]
	var reuse_checkpoint: bool = step["reuse_checkpoint"]
	var advanced := 0
	var refusal := ""
	if not step["resuming"] and (not _submodule_plan_inspected or paths != _submodule_plan_paths or current != _submodule_plan):
		refusal = "The inspected plan changed after confirmation opened."
	for entry: Dictionary in updates:
		if not refusal.is_empty():
			break
		var continuing: bool = step["resuming"] or advanced > 0
		var tip := LinkedPull.submodule_group_tip(current if continuing else {})
		if _read_submodule_plan(paths) != current or tip.get("tip") != expected_tip:
			refusal = "The submodule group or latest recovery record changed after confirmation opened."
			break
		if not _group_receipts_fit(tip, updates.size() - advanced - int(reuse_checkpoint), continuing):
			refusal = "The recovery record store cannot hold every remaining checkpoint."
			break
		if not reuse_checkpoint:
			var staged := LinkedPull.submodule_step_receipt(current, previous, expected_tip)
			previous = staged.get("record", "")
			if previous.length() != 64 or not previous.is_valid_hex_number(false):
				refusal = "Git could not save the recovery checkpoint. " + str(staged.get("reason", ""))
				break
			expected_tip = previous
		reuse_checkpoint = false
		var checkpoint := _verified_submodule_step_receipt()
		if checkpoint.get("record") != previous or checkpoint.get("plan") != current or checkpoint.get("entry") != entry \
				or _read_submodule_plan(paths) != current:
			refusal = "The submodule group changed after its checkpoint was saved."
			break
		var adapter := _git_adapter(&"apply_planned_local_submodule_step")
		if adapter == null:
			refusal = "Kotlin Git planned submodule updates are unavailable in this editor."
			break
		var applied: bool = adapter.call(&"apply_planned_local_submodule_step", _recorded_submodule_witness(entry, current))
		adapter.free()
		if not applied:
			refusal = "Git refused the reviewed submodule update: " + entry["path"]
			break
		advanced += 1
		var observed := _read_submodule_plan(paths)
		var progress := SubmodulePlan.compare(current, observed)
		if progress.get("status") != "ordered" or progress.get("advanced") != 1 \
				or LinkedPull.submodule_group_tip(observed).get("tip") != expected_tip:
			refusal = "The submodule group changed after the last checkout."
			break
		current = observed
	var summary := "Updated %d of %d reviewed submodule checkouts." % [advanced, updates.size()]
	_show_result(summary if refusal.is_empty() else summary + "\n" + refusal + "\nReview the remaining checkouts before retrying.")


func _missing_directory_follow_up(result: Dictionary, mode: String) -> String:
	var directories := int(result.get("remaining_directories", 0))
	var files := int(result.get("remaining_loose_files", 0))
	if directories > 0:
		var detail := "\n1 verified missing directory remains." if directories == 1 else "\n%d verified missing directories remain." % directories
		if mode.ends_with("-directory"):
			return detail + " Run this action again to review the next subtree."
		var next := SUBMODULE_RECOVER_ORIGINAL_DIRECTORY_MENU_LABEL if mode == "recover-original-file" else SUBMODULE_RECOVER_DIRECTORY_MENU_LABEL
		return detail + " Run " + next + " to review the next subtree."
	if files > 0:
		var detail := "\n1 verified missing file remains under an existing parent." if files == 1 else "\n%d verified missing files remain under existing parents." % files
		var next := SUBMODULE_RECOVER_ORIGINAL_FILE_MENU_LABEL if mode.begins_with("recover-original-") else SUBMODULE_RECOVER_FILE_MENU_LABEL
		return detail + " Run " + next + "."
	return ""


func _missing_structural_follow_up(result: Dictionary, mode: String) -> String:
	var paths: Array = result.get("pending_structural_exchanges", [])
	if paths.is_empty():
		return ""
	var next := SUBMODULE_REWIND_FILE_MENU_LABEL if mode.begins_with("recover-original-") else SUBMODULE_COMPLETE_FILE_MENU_LABEL
	if paths.size() == 1:
		return "\nVerified file/directory replacement remains at %s. Run %s to review it." % [paths[0], next]
	return "\n%d verified file/directory replacements remain. Run %s to review %s next." % [paths.size(), next, paths[0]]


func _open_submodule_shared_backup() -> void:
	_submodule_step.clear()
	if is_instance_valid(_submodule_step_dialog):
		_submodule_step_dialog.hide()
	if not is_instance_valid(_submodule_shared_backup_dialog):
		_submodule_shared_backup_dialog = ConfirmationDialog.new()
		_submodule_shared_backup_dialog.name = &"KotlinGitSubmoduleSharedIndexBackup"
		_submodule_shared_backup_dialog.title = SUBMODULE_RESTORE_SHARED_INDEX_BACKUP_LABEL
		_submodule_shared_backup_dialog.ok_button_text = "Verify Backup"
		_submodule_shared_backup_dialog.dialog_text = "Enter the absolute path of the original sharedindex file in an owned private backup directory outside this project."
		_submodule_shared_backup_path = LineEdit.new()
		_submodule_shared_backup_path.name = &"SharedIndexBackupPath"
		_submodule_shared_backup_path.placeholder_text = "/absolute/private-directory/sharedindex.…"
		_submodule_shared_backup_path.custom_minimum_size.x = 460
		_submodule_shared_backup_dialog.add_child(_submodule_shared_backup_path)
		_submodule_shared_backup_dialog.confirmed.connect(_verify_submodule_shared_backup)
		EditorInterface.get_base_control().add_child(_submodule_shared_backup_dialog)
	_submodule_shared_backup_path.clear()
	_submodule_shared_backup_dialog.popup_centered()


func _verify_submodule_shared_backup() -> void:
	var path := _submodule_shared_backup_path.text
	if not path.begins_with("/") or path != path.simplify_path() or path.contains("\n") or path.contains("\r"):
		_show_result("Enter the canonical absolute path of the shared index backup.")
		return
	_confirm_partial_submodule_step("recover-shared-index", path)


func _confirm_partial_submodule_step(mode: String = "finish", backup: String = "") -> void:
	_submodule_step.clear()
	var receipt := _verified_submodule_step_receipt()
	if receipt.has("reason"):
		_show_result(receipt["reason"])
		return
	var action: Dictionary = SUBMODULE_PARTIAL_ACTIONS[mode]
	var inspected := LinkedPull.partial_submodule_step(receipt["record"], mode, "", backup)
	var index: String = inspected.get("index", "")
	if inspected.get("state") != "ready" or index.length() != 64 or not index.is_valid_hex_number(false):
		_show_result(action["refusal"] + str(inspected.get("reason", "")))
		return
	_submodule_step = {"plan": receipt["plan"], "paths": receipt["paths"], "entry": receipt["entry"],
		"recovery": receipt["record"], "partial_index": index, "partial_mode": mode}
	var reverse := mode in ["rewind", "restore-index", "restore-whole", "recover-original-file", "recover-original-directory", "complete-original-file"]
	var prompt: String = action["prompt"]
	if mode in ["finish-whole", "restore-whole"]:
		var archive: String = inspected.get("archive", "")
		var entries := int(inspected.get("entries", 0))
		if not archive.begins_with("/") or entries < 1 or entries > 128:
			_submodule_step.clear()
			_show_result(action["refusal"])
			return
		_submodule_step["index_archive"] = archive
		_submodule_step["index_entries"] = entries
		if mode == "restore-whole":
			if not inspected.get("head_moves", true):
				prompt = "Detached HEAD is at the original commit. Only the exact original index will be restored."
			elif inspected.get("staged", false):
				prompt = "The verified original index is already restored. Only detached HEAD will move back."
		elif inspected.get("staged", false):
			prompt = "The verified target index is already staged. Only detached HEAD will advance."
		prompt += "\nVerified %s entries: %d\nOriginal index copy: %s" % ["original" if reverse else "target", entries, archive]
	elif mode == "repair-index":
		var head: String = inspected.get("head", "")
		if head != receipt["entry"]["current"] and head != receipt["entry"]["target"]:
			_submodule_step.clear()
			_show_result(action["refusal"])
			return
		reverse = head == receipt["entry"]["current"]
		prompt = "Repair stage-zero entries for detached HEAD %s.\n%s" % [head, prompt]
		if inspected.get("split_index_preserved", false):
			prompt += "\nThe existing shared index stays in place."
	elif mode == "recover-shared-index":
		var shard: String = inspected.get("shard", "")
		var oid := shard.trim_prefix("sharedindex.")
		var digest: String = inspected.get("sha256", "")
		var entries := int(inspected.get("entries", 0))
		if not shard.begins_with("sharedindex.") or oid.length() != str(receipt["entry"]["current"]).length() \
				or not oid.is_valid_hex_number(false) or digest.length() != 64 or not digest.is_valid_hex_number(false) \
				or entries < 1 or entries > 256:
			_submodule_step.clear()
			_show_result(action["refusal"])
			return
		_submodule_step["shared_index"] = shard
		_submodule_step["shared_index_digest"] = digest
		prompt += "\nShared index: %s\nSHA-256: %s\nVerified stage-zero entries: %d" % [shard, digest, entries]
		if not backup.is_empty():
			_submodule_step["shared_index_backup"] = backup
			prompt += "\nBackup: " + backup
	elif mode == "finish-index" or mode == "restore-index":
		var head: String = inspected.get("head", "")
		if head != receipt["entry"]["current"] and head != receipt["entry"]["target"]:
			_submodule_step.clear()
			_show_result(action["refusal"])
			return
		prompt += "\nDetached HEAD stays at " + head + "."
		if inspected.get("split_index_preserved", false):
			prompt += "\nThe existing shared index stays in place."
		if mode == "finish-index" and head == receipt["entry"]["current"]:
			prompt += "\nRun Finish Interrupted Detached Submodule Checkout to advance HEAD afterward."
		elif mode == "restore-index" and head == receipt["entry"]["target"]:
			prompt += "\nRun Restore Detached Submodule HEAD for Original Files to restore HEAD afterward."
	elif mode in ["recover-target-file", "recover-target-directory", "recover-original-file", "recover-original-directory", "complete-target-file", "complete-original-file"]:
		var file: String = inspected.get("file", "")
		if file.is_empty() or file.is_absolute_path() or file.simplify_path() != file or "\n" in file:
			_submodule_step.clear()
			_show_result(action["refusal"])
			return
		if mode in ["recover-target-directory", "recover-original-directory"]:
			prompt += "\nMissing directory: %s (%d files)" % [file, inspected.get("files", 0)]
			if inspected.get("mixed_staging", false):
				prompt += "\nVerified mixed staging stays unchanged."
		elif mode in ["complete-target-file", "complete-original-file"]:
			var structural: bool = inspected.get("structural", false)
			if structural:
				var old_kind := "directory" if inspected.get("retained_directory", false) else "file"
				var new_kind := "directory" if inspected.get("replacement_directory", false) else "file"
				prompt = "Replace the verified %s with the recorded %s and retain the displaced %s. The index and HEAD stay in place." % [old_kind, new_kind, old_kind]
				prompt += "\nPath to exchange: " + file
			elif inspected.get("retire", false):
				prompt += "\nFile to retain and remove from the working tree: " + file
			else:
				prompt += "\nFile to exchange: " + file
			if inspected.get("mixed_staging", false):
				prompt += "\nVerified mixed staging stays unchanged."
			var remaining := int(inspected.get("remaining", 0))
			if remaining > 0:
				if structural:
					prompt += "\nVerified file/directory replacements remaining after this confirmation: %d." % remaining
				else:
					prompt += "\nVerified files remaining after this confirmation: %d." % remaining
		else:
			prompt += "\nMissing file: " + file
			if inspected.get("mixed_staging", false):
				prompt += "\nVerified mixed staging stays unchanged."
		var missing_count := int(inspected.get("remaining_missing", 0))
		if inspected.has("remaining_directories"):
			prompt += _missing_directory_follow_up(inspected, mode)
		elif missing_count > 0:
			prompt += "\nThis creates one file. Missing files remaining after this confirmation: %d." % missing_count
		var exchange_count := int(inspected.get("pending_exchange", 0))
		if exchange_count > 0:
			prompt += "\nVerified files still needing exchange afterward: %d." % exchange_count
		prompt += _missing_structural_follow_up(inspected, mode)
		if inspected.get("split_index_preserved", false):
			prompt += "\nVerified split staging stays unchanged."
	_open_submodule_step_dialog(action["title"], prompt + "\nRecovery record: " + str(receipt["record"]), reverse)
	if mode == "restore-index":
		_submodule_step_dialog.ok_button_text = "Restore Original Index"
	elif mode == "finish-index":
		_submodule_step_dialog.ok_button_text = "Finish Target Index"
	elif mode == "repair-index":
		_submodule_step_dialog.ok_button_text = "Repair Index"
	elif mode == "recover-shared-index":
		_submodule_step_dialog.ok_button_text = "Restore Shared Index"
	elif mode == "finish-whole":
		_submodule_step_dialog.ok_button_text = "Finish Checkout"
	elif mode in ["recover-target-file", "recover-original-file"]:
		_submodule_step_dialog.ok_button_text = "Create Missing File"
	elif mode == "complete-target-file":
		_submodule_step_dialog.ok_button_text = "Complete Target Layout" if inspected.get("structural", false) else "Complete Target File"
	elif mode == "complete-original-file":
		_submodule_step_dialog.ok_button_text = "Restore Original Layout" if inspected.get("structural", false) else "Restore Original File"
	elif mode in ["recover-target-directory", "recover-original-directory"]:
		_submodule_step_dialog.ok_button_text = "Create Missing Directory"

func _open_submodule_retained_lookup() -> void:
	if not is_instance_valid(_submodule_retained_lookup):
		_submodule_retained_lookup = ConfirmationDialog.new()
		_submodule_retained_lookup.name = &"KotlinGitSubmoduleRetainedReceipt"
		_submodule_retained_lookup.title = SUBMODULE_FIND_RETAINED_MENU_LABEL
		_submodule_retained_lookup.ok_button_text = "Find Retained Files"
		_submodule_retained_lookup_input = LineEdit.new()
		_submodule_retained_lookup_input.name = &"RetainedExchangeReceiptId"
		_submodule_retained_lookup_input.placeholder_text = "Complete recovery receipt ID"
		_submodule_retained_lookup_input.custom_minimum_size.x = 460
		_submodule_retained_lookup.add_child(_submodule_retained_lookup_input)
		_submodule_retained_lookup.confirmed.connect(_find_submodule_retained_exchange)
		EditorInterface.get_base_control().add_child(_submodule_retained_lookup)
	_submodule_retained_lookup_input.clear()
	_submodule_retained_lookup.popup_centered()


func _find_submodule_retained_exchange() -> void:
	var record := _submodule_retained_lookup_input.text.strip_edges().to_lower()
	if record.length() != 64 or not record.is_valid_hex_number(false):
		_show_result("Enter the complete 64-character recovery receipt ID.")
		return
	_show_submodule_retained_exchange(record, true)


func _open_submodule_retained_exchange() -> void:
	var receipt := _verified_submodule_step_receipt()
	if receipt.has("reason"):
		_show_result(receipt["reason"])
		return
	_show_submodule_retained_exchange(receipt["record"], false)


func _show_submodule_retained_exchange(record: String, exact: bool) -> void:
	_submodule_retained_receipt = ""
	var report := LinkedPull.retained_submodule_exchange_at_receipt(record) if exact else LinkedPull.retained_submodule_exchanges(record)
	var archives: Variant = report.get("archives")
	if report.get("state") != "ready" or not archives is Array:
		_show_result("Retained submodule export refused. " + str(report.get("reason", "")))
		return
	if archives.is_empty():
		_show_result("The selected recovery receipt has no displaced file to export." if exact else
			"The verified recovery history has no displaced file to export.")
		return
	if not is_instance_valid(_submodule_retained_dialog):
		_submodule_retained_dialog = ConfirmationDialog.new()
		_submodule_retained_dialog.name = &"KotlinGitSubmoduleRetainedExchange"
		_submodule_retained_dialog.title = SUBMODULE_EXPORT_RETAINED_MENU_LABEL
		_submodule_retained_dialog.ok_button_text = "Export File Copy"
		var controls := VBoxContainer.new()
		_submodule_retained_dialog.add_child(controls)
		_submodule_retained_choice = OptionButton.new()
		_submodule_retained_choice.name = &"RetainedExchangeArchive"
		_submodule_retained_choice.item_selected.connect(func(_index: int) -> void: _update_submodule_retained_export())
		controls.add_child(_submodule_retained_choice)
		_submodule_retained_directory = LineEdit.new()
		_submodule_retained_directory.name = &"RetainedExchangeOutput"
		_submodule_retained_directory.placeholder_text = "Absolute path to a private directory outside Git"
		_submodule_retained_directory.custom_minimum_size.x = 460
		controls.add_child(_submodule_retained_directory)
		_submodule_retained_dialog.confirmed.connect(_export_submodule_retained_exchange)
		_submodule_retained_dialog.canceled.connect(func() -> void: _submodule_retained_receipt = "")
		EditorInterface.get_base_control().add_child(_submodule_retained_dialog)
	_submodule_retained_choice.clear()
	for entry: Dictionary in archives:
		var end := " · edited" if entry["edited"] else ""
		var archive: String = entry["archive"]
		var kind := " · ZIP directory" if entry.get("directory", false) else ""
		var label := "%s/%s (%s, %d bytes)%s%s · %s" % [entry["submodule"], entry["path"], entry["side"], entry["size"], end, kind, archive.right(12)]
		_submodule_retained_choice.add_item(label)
		_submodule_retained_choice.set_item_metadata(_submodule_retained_choice.item_count - 1, entry)
	_submodule_retained_choice.select(0)
	_submodule_retained_receipt = record
	_submodule_retained_exact = exact
	_submodule_retained_directory.clear()
	_update_submodule_retained_export()
	_submodule_retained_dialog.popup_centered()


func _update_submodule_retained_export() -> void:
	var entry: Dictionary = _submodule_retained_choice.get_selected_metadata()
	var directory: bool = entry.get("directory", false)
	_submodule_retained_dialog.ok_button_text = "Export ZIP Copy" if directory else "Export File Copy"
	_submodule_retained_dialog.dialog_text = "Export a verified retained directory as a ZIP." if directory else "Copy a verified retained file."


func _export_submodule_retained_exchange() -> void:
	var receipt := _submodule_retained_receipt
	_submodule_retained_receipt = ""
	if receipt.is_empty() or _submodule_retained_choice.selected < 0:
		return
	var entry: Dictionary = _submodule_retained_choice.get_selected_metadata()
	var result: Dictionary
	if _submodule_retained_exact:
		result = LinkedPull.retained_submodule_exchange_at_receipt(receipt, entry["archive"], entry["snapshot"],
			_submodule_retained_directory.text)
	else:
		result = LinkedPull.retained_submodule_exchanges(receipt, entry["archive"], entry["snapshot"],
			_submodule_retained_directory.text, entry["receipt"])
	if result.get("state") != "exported":
		_show_result("Retained submodule export refused. " + str(result.get("reason", "")))
		return
	var kind := "directory" if result.get("directory", false) else "file"
	_show_result("Retained submodule %s exported.\n%s\nSHA-256 %s" % [kind, result.get("bundle", ""), result.get("sha256", "")])


func _open_submodule_mixed_export() -> void:
	_submodule_export_snapshot.clear()
	var receipt := _verified_submodule_step_receipt()
	if receipt.has("reason"):
		_show_result(receipt["reason"])
		return
	var report := LinkedPull.mixed_submodule_files(receipt["record"])
	var snapshot: String = report.get("snapshot", "")
	var files: Variant = report.get("files")
	if report.get("state") != "ready" or snapshot.length() != 64 or not snapshot.is_valid_hex_number(false) \
			or not files is Dictionary or files.is_empty():
		_show_result("Mixed submodule export refused. " + str(report.get("reason", "")))
		return
	if not is_instance_valid(_submodule_export_dialog):
		_submodule_export_dialog = ConfirmationDialog.new()
		_submodule_export_dialog.name = &"KotlinGitSubmoduleFileExport"
		_submodule_export_dialog.title = SUBMODULE_EXPORT_MIXED_MENU_LABEL
		_submodule_export_dialog.ok_button_text = "Export ZIP Copy"
		_submodule_export_directory = LineEdit.new()
		_submodule_export_directory.name = &"SubmoduleExportDirectory"
		_submodule_export_directory.placeholder_text = "Absolute path to a private directory outside Git"
		_submodule_export_directory.custom_minimum_size.x = 460
		_submodule_export_dialog.add_child(_submodule_export_directory)
		_submodule_export_dialog.confirmed.connect(_export_submodule_mixed_files)
		_submodule_export_dialog.canceled.connect(func() -> void: _submodule_export_snapshot.clear())
		EditorInterface.get_base_control().add_child(_submodule_export_dialog)
	_submodule_export_snapshot = PackedStringArray([receipt["record"], snapshot])
	_submodule_export_directory.clear()
	var present: int = report.get("present", 0)
	var preview := "Export %d verified working files and %d staged files from %s. The checkout and index stay in place."
	var notice := preview % [present, report.get("staged_present", 0), receipt["entry"]["path"]]
	if files.size() > present:
		notice += "\nVerified absent paths in the manifest (%d)." % (files.size() - present)
	var staged_absent: int = report.get("staged_absent", 0)
	if staged_absent > 0:
		notice += "\nVerified absent staged paths in the manifest (%d)." % staged_absent
	_submodule_export_dialog.dialog_text = notice + "\nRecovery record: " + str(receipt["record"])
	_submodule_export_dialog.popup_centered()


func _export_submodule_mixed_files() -> void:
	var snapshot := _submodule_export_snapshot
	_submodule_export_snapshot = PackedStringArray()
	if snapshot.size() != 2:
		return
	var result := LinkedPull.mixed_submodule_files(snapshot[0], snapshot[1], _submodule_export_directory.text)
	var bundle: String = result.get("bundle", "")
	if result.get("state") != "exported" or bundle.is_empty():
		_show_result("Mixed submodule export refused. " + str(result.get("reason", "")))
		return
	_show_result("Mixed submodule export complete.\n%s\nSHA-256 %s" % [bundle, result.get("sha256", "")])


func _confirm_recorded_group_rollback() -> void:
	_submodule_step.clear()
	var receipt := _verified_submodule_step_receipt()
	if receipt.has("reason"):
		_show_result(receipt["reason"])
		return
	var current := _read_submodule_plan(receipt["paths"])
	var checked := LinkedPull.recorded_group_rollback(current)
	if checked.get("state") == "complete" and checked.get("tip") == receipt["record"]:
		_show_result("Every recorded checkout is at its original state.")
		return
	var plan: Variant = checked.get("plan")
	var entry: Variant = checked.get("entry")
	var identifier: Variant = checked.get("record")
	if checked.get("state") != "ready" or checked.get("tip") != receipt["record"] \
			or not identifier in receipt["chain"] or not SubmodulePlan._valid_stored_plan(plan) \
			or not entry is Dictionary or not entry in plan["entries"]:
		_show_result("Git could not verify the previous recorded submodule checkout. " + str(checked.get("reason", "")))
		return
	_submodule_step = {"plan": current, "paths": receipt["paths"], "entry": entry, "recorded_plan": plan,
		"recovery": identifier, "group_tip": receipt["record"], "reverse": true}
	_open_submodule_step_dialog(SUBMODULE_GROUP_ROLLBACK_MENU_LABEL,
		"Restore this one checkout in reverse recorded order.\nRecovery record: " + str(identifier), true)


func _confirm_all_recorded_group_rollback() -> void:
	_submodule_step.clear()
	var receipt := _verified_submodule_step_receipt()
	if receipt.has("reason"):
		_show_result(receipt["reason"])
		return
	var current := _read_submodule_plan(receipt["paths"])
	var checked := LinkedPull.recorded_group_rollback(current, true)
	var rows: Variant = checked.get("steps", [])
	if checked.get("state") == "complete" and checked.get("tip") == receipt["record"]:
		_show_result("Every recorded checkout is at its original state.")
		return
	if checked.get("state") != "ready" or checked.get("tip") != receipt["record"] or not rows is Array \
			or rows.is_empty() or rows.size() > SUBMODULE_GROUP_LIMIT:
		_show_result("Git could not verify the recorded submodule group. " + str(checked.get("reason", "")))
		return
	var descriptions := PackedStringArray()
	var staged_rows := {}
	for observed: Dictionary in current.get("entries", []):
		staged_rows[observed["path"]] = observed
	for row: Variant in rows:
		if not row is Dictionary or not row.get("record") in receipt["chain"] \
				or not row.get("path") in receipt["paths"] or not row.get("from") is String or not row.get("to") is String:
			_show_result("Git could not verify the recorded submodule group.")
			return
		descriptions.append("%s\n%s → %s\nRecovery record: %s" % [row["path"], row["from"], row["to"], row["record"]])
	_submodule_step = {"paths": receipt["paths"], "all_group_steps": rows, "plan": current, "observed_rows": staged_rows,
		"group_tip": receipt["record"], "entry": receipt["entry"]}
	_open_submodule_step_dialog(SUBMODULE_GROUP_ROLLBACK_ALL_MENU_LABEL,
		"Restore these checkouts in the reviewed reverse order. Each checkout is separate. If Git stops, reopen this action to review the remaining checkouts.",
		true, "\n\n".join(descriptions))
	_submodule_step_dialog.ok_button_text = "Restore Verified Group"


func _apply_all_recorded_group_rollback(step: Dictionary) -> void:
	var paths: PackedStringArray = step["paths"]
	var reviewed: Array = step["all_group_steps"]
	var completed := 0
	var failure := ""
	while completed < reviewed.size():
		var current := _read_submodule_plan(paths)
		var pending := LinkedPull.recorded_group_rollback(current, true)
		if (completed == 0 and current != step["plan"]) or pending.get("state") != "ready" \
				or pending.get("tip") != step["group_tip"] or pending.get("steps") != reviewed.slice(completed):
			failure = "The recorded submodule group changed after confirmation opened. " + str(pending.get("reason", ""))
			break
		var remaining_are_unchanged := true
		for pending_step: Dictionary in reviewed.slice(completed):
			if not step["observed_rows"][pending_step["path"]] in current["entries"]:
				remaining_are_unchanged = false
				break
		if not remaining_are_unchanged:
			failure = "A reviewed checkout changed after confirmation opened."
			break
		var plan: Variant = pending.get("plan")
		var entry: Variant = pending.get("entry")
		var expected: Dictionary = reviewed[completed]
		if pending.get("record") != expected["record"] \
				or not SubmodulePlan._valid_stored_plan(plan) or not entry is Dictionary or not entry in plan["entries"] \
				or entry["path"] != expected["path"] or entry["target"] != expected["from"] or entry["current"] != expected["to"]:
			failure = "Git could not verify the next reviewed checkout."
			break
		var adapter := _git_adapter(&"rollback_recorded_local_submodule_step")
		if adapter == null:
			failure = "Kotlin Git rollback is unavailable in this editor."
			break
		var applied: bool = adapter.call(&"rollback_recorded_local_submodule_step", _recorded_submodule_witness(entry, plan))
		adapter.free()
		if not applied:
			failure = "Git refused to restore the reviewed checkout: " + expected["path"]
			break
		completed += 1
	if failure.is_empty():
		var settled := LinkedPull.recorded_group_rollback(_read_submodule_plan(paths), true)
		if settled.get("state") != "complete" or settled.get("tip") != step["group_tip"]:
			failure = "Git could not verify the final recorded group."
	var summary := "Restored %d of %d reviewed submodule checkouts." % [completed, reviewed.size()]
	_show_result(summary if failure.is_empty() else summary + "\n" + failure + "\nReview the remaining checkouts before retrying.")


func _confirm_recorded_submodule_rollback() -> void:
	_submodule_step.clear()
	var receipt := _verified_submodule_step_receipt()
	if receipt.has("reason"):
		_show_result(receipt["reason"])
		return
	var current := _read_submodule_plan(receipt["paths"])
	var progress := SubmodulePlan.compare(receipt["plan"], current)
	if progress["status"] != "ordered" or progress["advanced"] != 1:
		_show_result("The current state does not match a completed recorded submodule step.")
		return
	_submodule_step = {"plan": current, "paths": receipt["paths"], "entry": receipt["entry"],
		"recovery": receipt["record"], "recorded_plan": receipt["plan"], "reverse": true}
	_open_submodule_step_dialog(SUBMODULE_ROLLBACK_MENU_LABEL,
		"Restore the original branch or detached checkout without changing named refs.\nRecovery record: " +
		str(receipt["record"]), true)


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
