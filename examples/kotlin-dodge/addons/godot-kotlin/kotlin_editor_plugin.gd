@tool
extends EditorPlugin

# K2 already filtered these candidates. CodeEdit's word scan cannot delimit
# Kotlin template entries or an identifier suffix beyond the caret.
class HelperCode extends CodeEdit:
	var offered_text := ""

	func _filter_code_completion_candidates(candidates: Array[Dictionary]) -> Array[Dictionary]:
		offered_text = text
		return candidates

	func _confirm_code_completion(_replace: bool) -> void:
		var index := get_code_completion_selected_index()
		if index < 0:
			return
		var option := get_code_completion_option(index)
		cancel_code_completion()
		if get_caret_count() != 1 or has_selection() or text != offered_text:
			return
		var edit := str(option.get("default_value", "")).split(":")
		if edit.size() != 5:
			return
		for field in edit:
			if not field.is_valid_int():
				return
		var row := get_caret_line()
		var col := get_caret_column()
		var start := int(edit[3])
		var finish := int(edit[4])
		if get_version() != int(edit[0]) or row != int(edit[1]) or col != int(edit[2]):
			return
		if start < 0 or start > col or finish < col or finish > get_line(row).length():
			return
		begin_complex_operation()
		select(row, start, row, finish)
		insert_text_at_caret(option["insert_text"])
		end_complex_operation()


# P1-8b — the editor half of a source-free Kotlin export.
#
# An export writes `.godot/global_script_class_cache.cfg` filtered down to the paths it exports
# (editor/export/editor_export_platform.cpp:1851-1868), so a `@GlobalClass` Kotlin script only survives into the
# product if its `.kt` path is one of them. The presets therefore list `scripts/*.kt` in `include_filter`, and the
# export plugin below `skip()`s every one of those files: the path is in the export set, the bytes are never
# stored (`do_export = false` when the plugin skipped, :1529-1531). The compiled path registry answers every load,
# so the product needs no source at all.

#
# P3-3 — and the editor's Kotlin build panel (kotlin_build_panel.gd): one-click staged build, the errors it printed
# as a list, and "open at file:line".

const KotlinExportPlugin := preload("res://addons/godot-kotlin/kotlin_export_plugin.gd")
const KotlinExactInt64Inspector := preload("res://addons/godot-kotlin/kotlin_exact_int64_inspector.gd")
const KotlinBuildPanel := preload("res://addons/godot-kotlin/kotlin_build_panel.gd")

var _export_plugin: EditorExportPlugin = null
var _exact_int64_inspector: EditorInspectorPlugin = null
var _build_panel: Control = null

func _enter_tree() -> void:
	set_process(false)
	if OS.get_name() == "macOS":
		add_tool_menu_item(SOURCE_MENU, _edit_selection)
		add_tool_menu_item(TEMPLATE_MENU, _template_complete)
		add_tool_menu_item(TAIL_MENU, _template_complete.bind(true))
	_export_plugin = KotlinExportPlugin.new()
	add_export_plugin(_export_plugin)
	_exact_int64_inspector = KotlinExactInt64Inspector.new()
	add_inspector_plugin(_exact_int64_inspector)
	_build_panel = KotlinBuildPanel.new()
	add_control_to_bottom_panel(_build_panel, "Kotlin Build")
	Engine.set_meta("godot_kotlin_build_panel", _build_panel)
	Engine.set_meta("godot_kotlin_plugin", self)

# P3-4 — a running editor keeps the library image it mapped (the staged build replaces the file by rename, and an
# in-process extension reload is not shipped), so a new script or method reaches the editor through a restart:
# unsaved scenes are saved and reopened by the new process. The build panel's "Restart Editor" button calls this.
func restart_editor_after_build() -> void:
	if EditorInterface.is_playing_scene():
		EditorInterface.stop_playing_scene()
	# `restart_editor(true)` saves through `_save_scene_with_preview` and restarts in the same call, which measured as
	# losing the edit (P3-4: speed reopened as 1.0). Save first, let the save land, then restart.
	EditorInterface.save_all_scenes()
	for i in 10:
		await get_tree().process_frame
	EditorInterface.restart_editor(false)

func show_build_panel() -> void:
	if _build_panel != null:
		make_bottom_panel_item_visible(_build_panel)

func _exit_tree() -> void:
	if OS.get_name() == "macOS":
		remove_tool_menu_item(SOURCE_MENU)
		remove_tool_menu_item(TEMPLATE_MENU)
		remove_tool_menu_item(TAIL_MENU)
	_template_reset()
	_release_helper()
	if _exact_int64_inspector != null:
		remove_inspector_plugin(_exact_int64_inspector)
		_exact_int64_inspector = null
	if _export_plugin != null:
		remove_export_plugin(_export_plugin)
		_export_plugin = null
	if _build_panel != null:
		Engine.remove_meta("godot_kotlin_build_panel")
		Engine.remove_meta("godot_kotlin_plugin")
		remove_control_from_bottom_panel(_build_panel)
		_build_panel.queue_free()
		_build_panel = null

# Helpers are source files, not instantiable Kotlin scripts. Never take over a resource path.
const TAIL_MENU := "Replace Selected Kotlin Template Tail"
const TEMPLATE_MENU := "Complete Kotlin Template"
const TEMPLATE_REQUEST := &"godot_kotlin_template_request"
const TEMPLATE_TAIL := &"godot_kotlin_template_tail"
const TEMPLATE_ANSWER := &"godot_kotlin_template_answer"
var _template_editor: CodeEdit
var _template_script: Script
var _template_path := ""
var _template_text := ""
var _template_stamp := ""
var _template_deadline := 0
var _template_choices: ItemList
var _template_start := 0
var _template_end := 0

var _template_tail := Vector2i(-1, -1)
var _template_original_caret := Vector2i.ZERO
var _template_viewport: Viewport

func _template_focus_changed(control: Control) -> void:
	if control != _template_editor:
		_template_reset()

func _template_stop_waiting() -> void:
	if is_instance_valid(_template_viewport) and _template_viewport.gui_focus_changed.is_connected(_template_focus_changed):
		_template_viewport.gui_focus_changed.disconnect(_template_focus_changed)
	_template_viewport = null

func _template_reset() -> void:
	_template_stop_waiting()
	set_process(false)
	if is_instance_valid(_template_editor):
		for key in [TEMPLATE_REQUEST, TEMPLATE_ANSWER, TEMPLATE_TAIL]:
			if _template_editor.has_meta(key):
				_template_editor.remove_meta(key)
	if is_instance_valid(_template_choices):
		_template_choices.queue_free()
	_template_choices = null
	if _template_tail.y >= 0 and is_instance_valid(_template_editor):
		var code := _template_editor
		if code.get_caret_count() == 1 and not code.has_selection() and _template_version(code) == _template_stamp and code.text == _template_text:
			var row := code.get_caret_line()
			var col := code.get_caret_column()
			code.set_caret_line(_template_original_caret.y, false)
			code.set_caret_column(_template_original_caret.x, false)
			code.select(row, col, _template_tail.y, _template_tail.x)
	_template_tail = Vector2i(-1, -1)
	_template_editor = null
	_template_script = null
	_template_text = ""
	_template_path = ""
	_template_stamp = ""

func _template_version(code: CodeEdit) -> String:
	return "%d:%d:%d" % [code.get_version(), code.get_caret_line(), code.get_caret_column()]

func _template_current() -> bool:
	var scripts := EditorInterface.get_script_editor()
	var tab := scripts.get_current_editor()
	return is_instance_valid(_template_editor) and tab != null and tab.get_base_editor() == _template_editor \
		and scripts.get_current_script() == _template_script and _template_script.resource_path == _template_path \
		and _template_editor.editable and _template_editor.get_caret_count() == 1 and not _template_editor.has_selection() \
		and _template_version(_template_editor) == _template_stamp and Time.get_ticks_msec() < _template_deadline

# Validate only explicitly selected suffixes. Keep newlines outside arguments
# so a comment cannot splice two different identifier fragments together.
func _template_chain(tail: String) -> bool:
	if tail.length() > 4096 or tail.count("\n") >= 64:
		return false
	var shape := ""
	var stack := ""
	var strings: Array[String] = []
	var arities: Array[int] = []
	var arity := 1
	var quote := ""
	var block := 0
	var i := 0
	while i < tail.length():
		var c := tail[i]
		var pair := tail.substr(i, 2)
		i += 1
		if block > 0:
			if pair == "/*" or pair == "*/":
				block += 1 if pair == "/*" else -1
				i += 1
			elif c == "\n" and stack.is_empty():
				shape += c
			continue
		# Save both delimiter and interpolation arity across nested expressions.
		if not quote.is_empty():
			if quote != "'" and c == "$":
				var start := i - 1
				while i < tail.length() and tail[i] == "$":
					i += 1
				if i - start >= arity and i < tail.length() and tail[i] == "{":
					strings.append(quote)
					arities.append(arity)
					stack += "$"
					quote = ""
					i += 1
				continue
			if quote.length() == 3:
				if c == '"':
					var start := i - 1
					while i < tail.length() and tail[i] == '"':
						i += 1
					if i - start >= 3:
						quote = ""
				continue
			if c == "\n":
				return false
			if c == "\\":
				i += 1
			elif c == quote:
				quote = ""
			continue
		if pair == "//":
			i = tail.find("\n", i)
			if i < 0:
				return false
			continue
		if pair == "/*":
			block = 1
			i += 1
			if stack.is_empty():
				shape += " "
			continue
		if c in ["(", "[", "{"]:
			if stack.is_empty():
				if c == "{":
					shape = shape.rstrip(" \t")
				if c == "[" or shape.is_empty() or shape.ends_with("\n"):
					return false
				if not (c == "{" and shape.ends_with("()")):
					if not ("a" + shape.right(1)).is_valid_identifier():
						return false
					shape += "()"
			stack += {"(": ")", "[": "]", "{": "}"}[c]
		elif c in [")", "]", "}"]:
			if c == "}" and stack.ends_with("$"):
				quote = strings.pop_back()
				arity = arities.pop_back()
			elif not stack.ends_with(c):
				return false
			stack = stack.left(-1)
		elif stack.is_empty():
			shape += c
		elif c == '"' or c == "'":
			quote = c
			arity = 1
			if c == '"':
				var prefix := i - 2
				while prefix >= 0 and tail[prefix] == "$":
					prefix -= 1
				arity = maxi(1, i - 2 - prefix)
				if tail.substr(i - 1, 3) == '"""':
					quote = '"""'
					i += 2
		elif c == ";" or c == "`":
			return false
	if block or not stack.is_empty() or not quote.is_empty():
		return false
	var lines := shape.split("\n")
	if not ("a" + lines[0].trim_suffix("()").strip_edges()).is_valid_identifier():
		return false
	for n in range(1, lines.size()):
		var part := lines[n].strip_edges()
		if part.is_empty() and n < lines.size() - 1:
			continue
		if not (part.begins_with(".") or part.begins_with("?.")) or not part.trim_prefix("?").trim_prefix(".").trim_suffix("()").is_valid_identifier():
			return false
	return lines.size() > 1

func _template_complete(replace_tail := false) -> void:
	_template_reset()
	var scripts := EditorInterface.get_script_editor()
	var tab := scripts.get_current_editor()
	var code := tab.get_base_editor() as CodeEdit if tab != null else null
	var script := scripts.get_current_script()
	if code == null or script == null or not script.resource_path.ends_with(".kt") or not code.editable \
			or code.has_selection() != replace_tail or code.get_caret_count() != 1:
		return
	if replace_tail:
		# Only the explicit command can consume a user-selected continuation.
		var row := code.get_selection_from_line()
		var col := code.get_selection_from_column()
		var last := code.get_selection_to_line()
		var end := code.get_selection_to_column()
		if last <= row or col <= 0 or end <= 0:
			return
		var tail := code.get_selected_text()
		if not _template_chain(tail):
			return
		var suffix := code.get_line(last).substr(end, 1)
		if not suffix.is_empty() and ("a" + suffix).is_valid_identifier():
			return
		code.set_meta(TEMPLATE_TAIL, tail)
		_template_original_caret = Vector2i(code.get_caret_column(), code.get_caret_line())
		_template_tail = Vector2i(end, last)
		code.deselect()
		code.set_caret_line(row)
		code.set_caret_column(col)
		code.adjust_viewport_to_caret()
	_template_editor = code
	_template_script = script
	_template_path = script.resource_path
	_template_text = code.text
	_template_stamp = _template_version(code)
	_template_deadline = Time.get_ticks_msec() + 20000
	code.cancel_code_completion()
	_template_viewport = code.get_viewport()
	_template_viewport.gui_focus_changed.connect(_template_focus_changed)
	code.set_meta(TEMPLATE_REQUEST, _template_stamp)
	set_process(true)
	code.request_code_completion(true)

func _process(_delta: float) -> void:
	if not _template_current():
		_template_reset()
		return
	if _template_choices != null:
		_template_layout()
		return
	var packet := str(_template_editor.get_meta(TEMPLATE_ANSWER, ""))
	if packet.is_empty():
		return
	var fields := packet.split(":")
	if not packet.begins_with(_template_stamp + ":") or fields.size() < 6 or not fields[3].is_valid_int() or not fields[4].is_valid_int():
		_template_reset()
		return
	_template_start = int(fields[3])
	_template_end = int(fields[4])
	var col := _template_editor.get_caret_column()
	var line := _template_editor.get_line(_template_editor.get_caret_line())
	if _template_start < 0 or _template_start >= col or col > _template_end or _template_end > line.length() or _template_editor.text != _template_text:
		_template_reset()
		return
	var prefix := line.substr(_template_start, col - _template_start)
	var choices := ItemList.new()
	_template_choices = choices
	for i in range(5, fields.size()):
		if fields[i].is_valid_identifier() and fields[i].begins_with(prefix):
			choices.add_item(fields[i])
	if choices.item_count == 0:
		_template_reset()
		return
	_template_stop_waiting()
	_template_editor.remove_meta(TEMPLATE_REQUEST)
	_template_editor.remove_meta(TEMPLATE_ANSWER)
	if _template_editor.has_meta(TEMPLATE_TAIL):
		_template_editor.remove_meta(TEMPLATE_TAIL)
	_template_editor.cancel_code_completion()
	_template_editor.add_child(choices)
	if not _template_layout():
		return
	choices.item_activated.connect(_template_apply.bind(choices))
	choices.focus_exited.connect(_template_dismiss.bind(choices.get_instance_id()), CONNECT_DEFERRED)
	choices.select(0)
	choices.grab_focus()

# CodeEdit can scroll or resize without changing the caret or the document version.
func _template_layout() -> bool:
	var code := _template_editor
	var menu := _template_choices
	var cell := code.get_rect_at_line_column(code.get_caret_line(), code.get_caret_column())
	var bounds := code.size.floor()
	var above := float(cell.position.y) - 4.0
	var below := bounds.y - cell.end.y - 4.0
	var desired := minf(200.0, menu.item_count * 30.0 + 16.0)
	var down := below >= desired or below >= above
	var height := minf(desired, below if down else above)
	var minimum := menu.get_combined_minimum_size()
	if cell.size.y <= 0 or cell.position.x < 0 or cell.position.x >= bounds.x or height < maxf(minimum.y, code.get_line_height() + 8.0) or bounds.x < minimum.x:
		var restore := menu.has_focus() and code.is_visible_in_tree()
		_template_reset()
		if restore:
			code.grab_focus()
		return false
	menu.size = Vector2(minf(300.0, bounds.x), height)
	menu.position = Vector2(clampf(cell.position.x, 0.0, bounds.x - menu.size.x),
			cell.end.y + 4.0 if down else above - menu.size.y)
	return true

func _template_dismiss(menu_id: int) -> void:
	if is_instance_valid(_template_choices) and _template_choices.get_instance_id() == menu_id:
		_template_reset()

func _input(event: InputEvent) -> void:
	if not event is InputEventKey or not event.pressed:
		return
	if is_instance_valid(_template_viewport) and is_instance_valid(_template_editor) and _template_editor.has_focus() and event.is_action_pressed("ui_cancel"):
		_template_viewport.set_input_as_handled()
		_template_reset()
		return
	var choices := _template_choices
	if not is_instance_valid(choices) or not choices.has_focus():
		return
	var step := int(event.is_action_pressed("ui_down", true)) - int(event.is_action_pressed("ui_up", true))
	if step == 0 and not event.is_action_pressed("ui_accept") and not event.is_action_pressed("ui_cancel"):
		return
	choices.get_viewport().set_input_as_handled()
	if not _template_current():
		_template_reset()
		return
	var selected := choices.get_selected_items()
	var index := selected[0] if not selected.is_empty() else 0
	if step != 0:
		choices.select(clampi(index + step, 0, choices.item_count - 1))
		choices.ensure_current_is_visible()
	elif event.is_action_pressed("ui_cancel"):
		var editor := _template_editor
		_template_reset()
		editor.grab_focus()
	else:
		_template_apply(index, choices)

func _template_apply(index: int, choices: ItemList) -> void:
	if choices != _template_choices:
		return
	if not _template_current() or not is_instance_valid(_template_choices) or index < 0 \
			or index >= _template_choices.item_count or _template_editor.text != _template_text:
		_template_reset()
		return
	var code := _template_editor
	var name_text := _template_choices.get_item_text(index)
	var row := code.get_caret_line()
	var finish := _template_tail if _template_tail.y >= 0 else Vector2i(_template_end, row)
	_template_tail = Vector2i(-1, -1)
	_template_reset()
	code.begin_complex_operation()
	code.select(row, _template_start, finish.y, finish.x)
	code.insert_text_at_caret(name_text)
	code.end_complex_operation()
	code.grab_focus()

const SOURCE_MENU := "Edit Selected Kotlin Source"
const SOURCE_LIMIT := 2 * 1024 * 1024
var _source_window: ConfirmationDialog
var _source_code: CodeEdit
var _source_path := ""
var _source_bytes := PackedByteArray()
var _source_initial := ""
var _source_status: Label

func _edit_selection() -> void:
	var paths := EditorInterface.get_selected_paths()
	if paths.size() != 1 or not edit_helper_source(paths[0]):
		push_warning("Select one unregistered project .kt file (UTF-8, up to 2 MiB). Close the current source first.")

func _source_allowed(path: String) -> bool:
	if OS.get_name() != "macOS" or not path.begins_with("res://") or not path.ends_with(".kt") \
			or path.simplify_path() != path or path.contains("\\") or not FileAccess.file_exists(path):
		return false
	var directory := DirAccess.open("res://")
	for part in path.trim_prefix("res://").split("/"):
		if part.is_empty() or part.begins_with(".") or directory.is_link(part):
			return false
		if directory.dir_exists(part) and (not directory.get_directories().has(part) or directory.change_dir(part) != OK):
			return false
	return directory.get_files().has(path.get_file()) and not ResourceLoader.exists(path) and not ResourceLoader.has_cached(path)

func edit_helper_source(path: String) -> bool:
	if is_instance_valid(_source_window) or not _source_allowed(path):
		return false
	var input := FileAccess.open(path, FileAccess.READ)
	if input == null or input.get_length() > SOURCE_LIMIT:
		return false
	var bytes := input.get_buffer(input.get_length())
	if bytes.size() != input.get_length() or bytes.has(0):
		return false
	var text := bytes.get_string_from_utf8()
	if text.to_utf8_buffer() != bytes or text.replace("\r\n", "").contains("\r") \
			or (text.contains("\r\n") and text.replace("\r\n", "").contains("\n")):
		return false
	_source_path = path
	_source_bytes = bytes
	_source_initial = text.replace("\r\n", "\n")
	_source_window = ConfirmationDialog.new()
	_source_window.force_native = false
	_source_window.exclusive = false
	_source_window.title = path
	_source_window.dialog_hide_on_ok = false
	_source_window.ok_button_text = "Save"
	_source_window.cancel_button_text = "Close"
	var box := VBoxContainer.new()
	_source_window.add_child(box)
	_source_status = Label.new()
	_source_status.text = "Source only. Build and restart to register scripts."
	box.add_child(_source_status)
	_source_code = HelperCode.new()
	_source_code.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_source_code.gutters_draw_line_numbers = true
	_source_code.code_completion_enabled = true
	var lookup := Button.new()
	lookup.name = "KotlinLookup"
	lookup.text = "Go to Definition"
	lookup.focus_mode = Control.FOCUS_NONE
	lookup.pressed.connect(_lookup_helper)
	box.add_child(lookup)
	_source_code.text = _source_initial
	box.add_child(_source_code)
	EditorInterface.get_base_control().add_child(_source_window)
	_source_window.confirmed.connect(_save_helper)
	_source_window.canceled.connect(_close_helper, CONNECT_DEFERRED)
	_source_window.popup_centered_clamped(Vector2i(860, 560))
	Engine.set_meta("godot_kotlin_helper_ranges", _source_code.get_instance_id())
	Engine.set_meta("godot_kotlin_helper_editor", _source_code.get_instance_id())
	Engine.set_meta("godot_kotlin_helper_path", path)
	_source_code.grab_focus()
	return true

func _lookup_helper() -> void:
	if not is_instance_valid(_source_code) or _source_code.get_caret_count() != 1:
		return
	var word := _source_code.get_word_under_caret()
	if not word.is_empty():
		_source_code.symbol_lookup.emit(word, _source_code.get_caret_line(), _source_code.get_caret_column())

func _close_helper() -> void:
	if not is_instance_valid(_source_window):
		return
	if _source_code.text != _source_initial:
		var prompt := ConfirmationDialog.new()
		prompt.force_native = false
		prompt.dialog_text = "Discard unsaved Kotlin changes?"
		prompt.ok_button_text = "Discard"
		_source_window.add_child(prompt)
		prompt.confirmed.connect(_release_helper)
		prompt.canceled.connect(prompt.queue_free)
		_source_window.popup_centered_clamped(Vector2i(860, 560))
		prompt.popup_centered()
	else:
		_release_helper()

func _release_helper() -> void:
	if is_instance_valid(_source_window):
		Engine.remove_meta("godot_kotlin_helper_path")
		Engine.remove_meta("godot_kotlin_helper_ranges")
		Engine.remove_meta("godot_kotlin_helper_editor")
		_source_window.queue_free()
	_source_window = null
	_source_code = null
	_source_status = null
	_source_path = ""
	_source_bytes.clear()
	_source_initial = ""

func _get_unsaved_status(for_scene := "") -> String:
	if for_scene.is_empty() and is_instance_valid(_source_code) and _source_code.text != _source_initial:
		return "Unsaved Kotlin source: " + _source_path
	return ""

func _save_external_data() -> void:
	if not _get_unsaved_status("").is_empty():
		_save_helper()
		if is_instance_valid(_source_code):
			# A global editor shutdown cannot be cancelled here. Keep the draft
			# separate from the conflicting project file.
			var backup := "user://kotlin-draft-" + Crypto.new().generate_random_bytes(16).hex_encode() + ".txt"
			var file := FileAccess.open(backup, FileAccess.WRITE)
			if file != null and file.store_string(_source_code.text):
				file.close()
				push_warning("Kotlin source not saved. Draft: " + ProjectSettings.globalize_path(backup))
			else:
				push_error("Could not preserve unsaved Kotlin draft: " + _source_path)

func _save_helper() -> void:
	var path := _source_path
	var text := _source_code.text
	if _source_bytes.get_string_from_utf8().contains("\r\n"):
		text = text.replace("\n", "\r\n")
	var data := text.to_utf8_buffer()
	_source_status.text = "Cannot save. Check file size, permissions and encoding."
	const WRITE_BITS := FileAccess.UNIX_WRITE_OWNER | FileAccess.UNIX_WRITE_GROUP | FileAccess.UNIX_WRITE_OTHER
	if data.size() > SOURCE_LIMIT or data.has(0) or not _source_allowed(path) \
			or (FileAccess.get_unix_permissions(path) & WRITE_BITS) == 0:
		return
	var temp := path + ".tmp-" + Crypto.new().generate_random_bytes(16).hex_encode()
	var output := FileAccess.open(temp, FileAccess.WRITE)
	if output == null:
		return
	var written := data.is_empty() or output.store_buffer(data)
	output.close()
	if written and FileAccess.get_file_as_bytes(temp) == data and _source_allowed(path) \
			and FileAccess.set_unix_permissions(temp, FileAccess.get_unix_permissions(path)) == OK:
		_source_status.text = "Source changed on disk. Copy your edits before reopening."
		var current := FileAccess.open(path, FileAccess.READ)
		if current != null and current.get_length() == _source_bytes.size() and current.get_buffer(current.get_length()) == _source_bytes:
			_source_status.text = "Could not replace source file."
			if DirAccess.rename_absolute(temp, path) == OK:
				EditorInterface.get_resource_filesystem().update_file(path)
				_release_helper()
				return
	DirAccess.remove_absolute(temp)
