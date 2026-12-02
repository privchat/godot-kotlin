@tool
extends EditorPlugin

const OWNER := "res://dependency_owner.kres"
const FIRST := "res://dependency_first.tres"
const SECOND := "res://dependency_second.tres"
const THIRD := "res://dependency_third.tres"

func _enter_tree() -> void:
	_run.call_deferred()

func _fail(message: String) -> void:
	print("CSHARP_DEPENDENCYRENAME_FAIL ", message)
	get_tree().quit(1)

func _wait_idle(files: EditorFileSystem) -> bool:
	for _i in range(180):
		await get_tree().process_frame
		if not files.is_scanning():
			return true
	return false

func _selected_file_control(dock: FileSystemDock, path: String) -> Control:
	for node in dock.find_children("*", "Tree", true, false):
		var tree := node as Tree
		var selected := tree.get_selected()
		if selected != null and str(selected.get_metadata(0)) == path:
			return tree
	for node in dock.find_children("*", "ItemList", true, false):
		var list := node as ItemList
		for index in list.get_selected_items():
			if str(list.get_item_metadata(index)) == path:
				return list
	return null

func _rename_from_dock(from: String, to: String) -> bool:
	var dock := EditorInterface.get_file_system_dock()
	dock.navigate_to_path(from)
	var control: Control
	for _i in range(90):
		await get_tree().process_frame
		control = _selected_file_control(dock, from)
		if control != null:
			break
	if control == null:
		print("CSHARP_DEPENDENCYRENAME no selection ", from)
		return false
	# Deliver the shortcut only to the headless editor's control.
	control.grab_focus()
	var shortcut := InputEventKey.new()
	shortcut.keycode = KEY_ENTER if OS.get_name() == "macOS" else KEY_F2
	shortcut.pressed = true
	control.gui_input.emit(shortcut)
	for _i in range(30):
		await get_tree().process_frame
		for node in control.find_children("*", "LineEdit", true, false):
			var field := node as LineEdit
			if field.is_visible_in_tree() and field.text == from.get_file():
				field.text = to.get_file()
				field.text_submitted.emit(field.text)
				return true
	print("CSHARP_DEPENDENCYRENAME no rename field focus=", control.has_focus())
	return false

func _find_dependency_error() -> RichTextLabel:
	for node in get_tree().root.find_children("*", "RichTextLabel", true, false):
		var label := node as RichTextLabel
		if label.get_parsed_text().contains("Unable to update dependencies for:") and label.get_parsed_text().contains(OWNER):
			return label
	return null

func _run() -> void:
	var files := EditorInterface.get_resource_filesystem()
	if not await _wait_idle(files):
		_fail("initial filesystem")
		return
	var loader := ResourceFormatLoader.new()
	loader.set_script(load("@SCRIPT@"))
	if not loader.has_method(&"kotlin_dependency_renames"):
		_fail("attach loader")
		return
	var weak: WeakRef = weakref(loader)
	ResourceLoader.add_resource_format_loader(loader, true)
	var owner := FileAccess.open(OWNER, FileAccess.WRITE)
	if owner == null or ResourceSaver.save(Gradient.new(), FIRST) != OK:
		_fail("write fixtures")
		return
	owner.store_string(FIRST)
	owner.close()
	owner = null
	files.update_file(OWNER)
	files.update_file(FIRST)
	if ResourceLoader.get_dependencies(OWNER) != PackedStringArray([FIRST]):
		_fail("index dependency")
		return
	var mode := OS.get_environment("GODOT_DEPENDENCY_RENAME_RESULT")
	if not mode.is_empty():
		var result := {"legal": ERR_CANT_OPEN, "wrap-zero": 4294967296,
			"negative-wrap-zero": -4294967296}.get(mode, -1) as int
		if not loader.has_method(&"kotlin_set_dependency_rename_result") or result == -1:
			_fail("rename result fixture")
			return
		loader.call(&"kotlin_set_dependency_rename_result", result)
		var invoked := await _rename_from_dock(FIRST, SECOND)
		await get_tree().process_frame
		var moved := invoked and FileAccess.file_exists(SECOND) and not FileAccess.file_exists(FIRST)
		var owner_preserved := FileAccess.get_file_as_string(OWNER) == FIRST
		var error_label: RichTextLabel
		for _i in range(10):
			error_label = _find_dependency_error()
			if error_label != null:
				break
			await get_tree().process_frame
		var error_reported := error_label != null
		if error_reported:
			var dialog := error_label.get_parent() as AcceptDialog
			if dialog != null:
				dialog.hide()
		ResourceLoader.remove_resource_format_loader(loader)
		loader = null
		await get_tree().process_frame
		var detached := ResourceLoader.get_dependencies(OWNER).is_empty()
		print("CSHARP_DEPENDENCYRENAME_RESULT mode=", mode, " moved=", moved,
			" owner_preserved=", owner_preserved, " error_reported=", error_reported, " detached=", detached)
		for _i in range(10):
			await get_tree().process_frame
		var idle := await _wait_idle(files)
		get_tree().quit(0 if idle and moved and owner_preserved and error_reported and detached else 1)
		return
	var first_action := await _rename_from_dock(FIRST, SECOND)
	var first_rewrite: bool = first_action and FileAccess.file_exists(SECOND) and not FileAccess.file_exists(FIRST) 		and FileAccess.get_file_as_string(OWNER) == SECOND and loader.call("kotlin_dependency_renames") == 1
	if not first_rewrite or not await _wait_idle(files):
		_fail("first rename or remap")
		return
	files.update_file(OWNER)
	var second_action := await _rename_from_dock(SECOND, THIRD)
	var second_rewrite: bool = second_action and FileAccess.file_exists(THIRD) and not FileAccess.file_exists(SECOND) 		and FileAccess.get_file_as_string(OWNER) == THIRD and loader.call("kotlin_dependency_renames") == 2
	if not await _wait_idle(files):
		_fail("final filesystem")
		return
	ResourceLoader.remove_resource_format_loader(loader)
	loader = null
	if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
		var lifetime := Node.new()
		lifetime.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _i in range(3):
			lifetime.call("CollectWrappers")
			await get_tree().process_frame
		lifetime.free()
	await get_tree().process_frame
	var released := weak.get_ref() == null
	var unregistered := ResourceLoader.get_dependencies(OWNER).is_empty()
	# The dock defers an editor filesystem refresh after a move.
	for _i in range(10):
		await get_tree().process_frame
	if not await _wait_idle(files):
		_fail("deferred filesystem refresh")
		return

	print("CSHARP_DEPENDENCYRENAME first=", first_rewrite, " second=", second_rewrite, " unregistered=", unregistered,
		" released=", released)
	get_tree().quit(0 if second_rewrite and unregistered and released else 1)
