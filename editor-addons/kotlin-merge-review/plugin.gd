@tool
extends EditorPlugin

const MENU_LABEL := "Review Kotlin Git Merge Conflicts"

const MAX_FILE_BYTES := 256000
const MAX_TOTAL_BYTES := 2 * 1024 * 1024

var _panel: VBoxContainer
var _remote: LineEdit
var _rows: VBoxContainer
var _status: Label
var _apply: Button
var _plan: Dictionary
var _choices: Dictionary
var _native_button: Button
var _native_sync_pending := false


func _enter_tree() -> void:
	add_tool_menu_item(MENU_LABEL, _show_panel)
	get_tree().node_added.connect(_native_dock_changed)
	get_tree().node_removed.connect(_native_dock_changed)
	_queue_native_dock_sync()


func _exit_tree() -> void:
	get_tree().node_added.disconnect(_native_dock_changed)
	get_tree().node_removed.disconnect(_native_dock_changed)
	remove_tool_menu_item(MENU_LABEL)
	if is_instance_valid(_native_button):
		_native_button.free()
		_native_button = null
	if is_instance_valid(_panel):
		remove_control_from_bottom_panel(_panel)
		_panel.free()
		_panel = null
	_clear_plan()


func _native_dock_changed(node: Node) -> void:
	if node is EditorDock:
		_queue_native_dock_sync()


func _queue_native_dock_sync() -> void:
	if not _native_sync_pending:
		_native_sync_pending = true
		_sync_native_dock.call_deferred()


func _sync_native_dock() -> void:
	_native_sync_pending = false
	if not is_inside_tree() or is_instance_valid(_native_button):
		return
	if ProjectSettings.get_setting("editor/version_control/plugin_name", "") != "KotlinGitStatus":
		return
	var version := Engine.get_version_info()
	if not str(version.get("hash", "")).begins_with("c51ff06e8"):
		return
	for dock in EditorInterface.get_base_control().find_children("*", "EditorDock", true, false):
		if dock.layout_key != "VersionCommit":
			continue
		for bar in dock.find_children("*", "HFlowContainer", true, false):
			var children := bar.get_children()
			# Pinned native toolbar: Branches, Remotes, Fetch, Pull, Push, Extra options.
			if (children.size() != 6 or not children[0] is OptionButton or not children[1] is OptionButton
					or not children[2] is Button or not children[3] is Button or not children[4] is Button
					or not children[5] is MenuButton):
				continue
			var remote := children[1] as OptionButton
			_native_button = Button.new()
			_native_button.name = &"KotlinGitNativeMergeReview"
			_native_button.text = "Review Merge"
			_native_button.tooltip_text = "Review conflicts from the selected remote."
			_native_button.pressed.connect(_show_native_panel.bind(remote))
			bar.add_child(_native_button)
			return


func _show_native_panel(remote: OptionButton) -> void:
	_show_panel()
	var selected: Variant = remote.get_selected_metadata()
	if selected is String and not selected.is_empty():
		_remote.text = selected
		_remote.text_changed.emit(selected)


func _show_panel() -> void:
	if not is_instance_valid(_panel):
		_build_panel()
	make_bottom_panel_item_visible(_panel)


func _build_panel() -> void:
	_panel = VBoxContainer.new()
	_panel.name = &"KotlinGitMergeReview"
	_panel.custom_minimum_size.y = 220
	var toolbar := HBoxContainer.new()
	_panel.add_child(toolbar)
	_remote = LineEdit.new()
	_remote.name = &"Remote"
	_remote.text = "origin"
	_remote.placeholder_text = "Remote name"
	_remote.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_remote.text_changed.connect(func(_text: String):
		_clear_plan()
		_status.text = "Preview conflicts for the selected remote.")
	toolbar.add_child(_remote)
	var preview := Button.new()
	preview.name = &"Preview"
	preview.text = "Preview Conflicts"
	preview.pressed.connect(_preview)
	toolbar.add_child(preview)
	_apply = Button.new()
	_apply.name = &"Apply"
	_apply.text = "Commit Merge"
	_apply.disabled = true
	_apply.pressed.connect(_apply_plan)
	toolbar.add_child(_apply)
	_status = Label.new()
	_status.name = &"Status"
	_status.text = "Preview conflicts from the remote branch with the same name."
	_panel.add_child(_status)
	var scroll := ScrollContainer.new()
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_panel.add_child(scroll)
	_rows = VBoxContainer.new()
	_rows.name = &"Conflicts"
	_rows.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	scroll.add_child(_rows)
	add_control_to_bottom_panel(_panel, "Kotlin Git Merge")


func _request(remote: String, resolution: Dictionary) -> Dictionary:
	if not ClassDB.class_exists(&"KotlinGitStatus") or not ClassDB.can_instantiate(&"KotlinGitStatus"):
		return {}
	var adapter: Object = ClassDB.instantiate(&"KotlinGitStatus")
	var result: Dictionary = {}
	if adapter != null:
		if adapter.has_method(&"resolve_worktree_merge"):
			result = adapter.call(&"resolve_worktree_merge", remote, resolution)
		adapter.free()
	return result


func _clear_plan() -> void:
	_plan.clear()
	_choices.clear()
	if is_instance_valid(_rows):
		for row in _rows.get_children():
			row.free()
	if is_instance_valid(_apply):
		_apply.disabled = true


func _preview() -> void:
	_clear_plan()
	var result := _request(_remote.text.strip_edges(), {})
	if not result.get("ok", false):
		_status.text = "No reviewable conflicts. Check the remote, Git grants and editor state."
		return
	_plan = result
	_status.text = "Local %s, incoming %s. Choose a result for every conflict." % [
		str(result["local"]).left(12), str(result["incoming"]).left(12)]
	for conflict: Dictionary in result["conflicts"]:
		_add_conflict(conflict)


func _display_conflict_path(path: String) -> String:
	var display := path.replace("\\", "\\\\").replace("\t", "\\t")
	for code in range(1, 0xA0):
		if code < 0x20 or code >= 0x7F:
			display = display.replace(String.chr(code), "\\u%04X" % code)
	return display


func _add_conflict(conflict: Dictionary) -> void:
	var row := VBoxContainer.new()
	_rows.add_child(row)
	var path: String = conflict["path"]
	var title := Label.new()
	var structure: String = conflict.get("structure", "")
	var display_path := _display_conflict_path(path)
	title.text = display_path if structure.is_empty() else "%s: %s" % [structure, display_path]
	row.add_child(title)
	if not structure.is_empty():
		var layouts := Label.new()
		var ours := PackedStringArray(conflict["ours_paths"])
		var theirs := PackedStringArray(conflict["theirs_paths"])
		layouts.text = "Local: %s\nIncoming: %s" % [
			"(delete)" if ours.is_empty() else _display_conflict_path(", ".join(ours)),
			"(delete)" if theirs.is_empty() else _display_conflict_path(", ".join(theirs))]
		row.add_child(layouts)
	var choose := OptionButton.new()
	choose.name = &"Choice"
	choose.add_item("Choose a resolution")
	if structure.is_empty():
		choose.add_item("Keep local" if not str(conflict["ours"]).is_empty() else "Delete (local)")
		choose.add_item("Use incoming" if not str(conflict["theirs"]).is_empty() else "Delete (incoming)")
	else:
		choose.add_item("Use local layout")
		choose.add_item("Use incoming layout")
	row.add_child(choose)
	var text := TextEdit.new()
	text.name = &"MergedText"
	text.custom_minimum_size.y = 120
	text.visible = false
	var suggested: String = conflict.get("merge_text", "")
	var exact := bool(conflict.get("exact_text_required", false))
	var crlf := not exact and suggested.contains("\r\n")
	var markers := _merge_markers(_marker_lines(suggested))
	if markers != null:
		choose.add_item("Edit merge text (preserve line endings)" if exact else "Edit merge text")
		if exact:
			text.tooltip_text = "Escaped carriage returns and backslashes preserve the original bytes. Enter inserts a line feed."
			suggested = suggested.replace("\\", "\\\\").replace("\r", "\\r")
		else:
			suggested = _marker_lines(suggested)
		text.text = suggested
	row.add_child(text)
	text.text_changed.connect(func():
		if choose.selected == 3:
			_set_edited_text(path, text.text, suggested, markers, crlf, exact)
			_update_apply())
	choose.item_selected.connect(func(index: int):
		text.visible = index == 3
		match index:
			1:
				_choices[path] = "ours"
			2:
				_choices[path] = "theirs"
			3:
				_set_edited_text(path, text.text, suggested, markers, crlf, exact)
			_:
				_choices.erase(path)
		_update_apply())


func _merge_markers(suggested: String) -> RegEx:
	if suggested.is_empty():
		return null
	var opener := RegEx.create_from_string("(?m)^(<+) " + str(_plan["local"]) + "$").search(suggested)
	if opener == null:
		return null
	var width := str(opener.get_string(1).length())
	return RegEx.create_from_string("(?m)^(?:<{" + width + "} |>{" + width +
		"} |={" + width + "}$|[|]{" + width + "} )")


func _marker_lines(text: String) -> String:
	return text.replace("\r\n", "\n").replace("\r", "\n")


func _decode_exact_text(display: String) -> Variant:
	var parts := PackedStringArray()
	var start := 0
	var slash := display.find("\\")
	while slash != -1:
		parts.append(display.substr(start, slash - start))
		match display.substr(slash + 1, 1):
			"r":
				parts.append("\r")
			"\\":
				parts.append("\\")
			_:
				return null
		start = slash + 2
		slash = display.find("\\", start)
	parts.append(display.substr(start))
	return "".join(parts)


func _set_edited_text(path: String, text: String, suggested: String, markers: RegEx, crlf: bool, exact: bool) -> void:
	_choices.erase(path)
	if markers == null or text == suggested or text.contains("\r"):
		return
	var decoded = _decode_exact_text(text) if exact else text
	if decoded == null or markers.search(_marker_lines(decoded)) != null:
		return
	var payload: String = decoded.replace("\n", "\r\n") if crlf else decoded
	if payload.to_utf8_buffer().size() <= MAX_FILE_BYTES:
		_choices[path] = {"exact_text" if exact else "text": payload}


func _update_apply() -> void:
	var bytes := 0
	for choice in _choices.values():
		if choice is Dictionary:
			bytes += str(choice.get("exact_text", choice.get("text", ""))).to_utf8_buffer().size()
	_apply.disabled = _plan.is_empty() or _choices.size() != _plan["conflicts"].size() or bytes > MAX_TOTAL_BYTES


func _apply_plan() -> void:
	if _apply.disabled:
		return
	var outcome := _request(_remote.text.strip_edges(), {
		"local": _plan["local"], "incoming": _plan["incoming"], "choices": _choices})
	if outcome.get("applied", false):
		_clear_plan()
		_status.text = "Merge committed."
	else:
		_status.text = "Merge refused. Preview again if the branch, remote or editor state changed."
