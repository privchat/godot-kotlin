@tool
extends EditorPlugin

const SAMPLE := "res://sample.svg"
const MENU_LABEL := "FileSystem parity menu"
const TOOLTIP_LABEL := "FileSystem parity tooltip"
const KOTLIN_ADDON := "kotlin_tooltip_parity"

class MenuProbe extends EditorContextMenuPlugin:
	var requests: Array[Dictionary] = []
	var calls: Array[Dictionary] = []

	func _get_menu_options(data: Dictionary[StringName, Variant]) -> void:
		requests.append(data.duplicate(true))
		add_context_menu_item(MENU_LABEL, _choose)

	func _choose(data: Dictionary[StringName, Variant]) -> void:
		calls.append(data.duplicate(true))

class TooltipProbe extends EditorResourceTooltipPlugin:
	var calls: Array[Dictionary] = []
	var tooltip_ref: WeakRef

	func _handles(type: String) -> bool:
		return ClassDB.is_parent_class(type, "Texture2D")

	func _make_tooltip_for_path(path: String, metadata: Dictionary, base: Control) -> Control:
		calls.append({"path": path, "metadata": metadata.duplicate(true), "thread": Thread.is_main_thread()})
		var marker := Label.new()
		marker.text = TOOLTIP_LABEL
		base.add_child(marker)
		tooltip_ref = weakref(base)
		return base

var failures := 0
var preview_count := 0

func _enter_tree() -> void:
	_run.call_deferred()

func _expect(ok: bool, message: String) -> void:
	if not ok:
		failures += 1
		push_error(message)

func _frames(count: int) -> void:
	for i in count:
		await get_tree().process_frame

func _wait_for(predicate: Callable, timeout_ms := 5000) -> bool:
	var deadline := Time.get_ticks_msec() + timeout_ms
	while not predicate.call() and Time.get_ticks_msec() < deadline:
		await get_tree().process_frame
	return predicate.call()

func _row(dock: Control) -> Dictionary:
	for tree in dock.find_children("*", "Tree", true, false):
		var item: TreeItem = tree.get_selected()
		if tree.is_visible_in_tree() and item != null and str(item.get_metadata(0)) == SAMPLE:
			return {"control": tree, "position": tree.get_item_area_rect(item).get_center()}
	for list in dock.find_children("*", "ItemList", true, false):
		for i in list.item_count:
			if list.is_visible_in_tree() and list.is_selected(i) and str(list.get_item_metadata(i)) == SAMPLE:
				return {"control": list, "position": list.get_item_rect(i).get_center(), "index": i}
	return {}

func _menu(dock: Control, row: Dictionary) -> PopupMenu:
	var control: Control = row.control
	if control is Tree:
		control.item_mouse_selected.emit(row.position, MOUSE_BUTTON_RIGHT)
	else:
		control.item_clicked.emit(row.index, row.position, MOUSE_BUTTON_RIGHT)
	await _frames(3)
	for menu in dock.find_children("*", "PopupMenu", true, false):
		if menu.visible:
			return menu
	return null

func _option(menu: PopupMenu) -> int:
	if menu != null:
		for i in menu.item_count:
			if menu.get_item_text(i) == MENU_LABEL:
				return menu.get_item_id(i)
	return -1

func _selected_file(data: Dictionary) -> bool:
	return data.is_typed() and data.get_typed_key_builtin() == TYPE_STRING_NAME \
		and data.get(&"selected_files") is PackedStringArray \
		and data[&"selected_files"] == PackedStringArray([SAMPLE])

func _check_menu(dock: Control, row: Dictionary) -> void:
	for round_index in 2:
		var probe := MenuProbe.new()
		var lifetime := weakref(probe)
		add_context_menu_plugin(EditorContextMenuPlugin.CONTEXT_SLOT_FILESYSTEM, probe)
		var menu := await _menu(dock, row)
		var id := _option(menu)
		_expect(id >= 0, "modern menu item absent")
		if id >= 0:
			menu.id_pressed.emit(id)
		if menu != null:
			menu.hide()
		_expect(probe.requests.size() == 1 and _selected_file(probe.requests[0]), "invalid modern menu request shape")
		_expect(probe.calls.size() == 1 and _selected_file(probe.calls[0]), "invalid modern menu action payload")
		if not probe.requests.is_empty():
			print("FILESYSTEM_MENU round=", round_index, " payload=", probe.requests[0])
		remove_context_menu_plugin(probe)
		var request_count := probe.requests.size()
		menu = await _menu(dock, row)
		_expect(_option(menu) < 0 and probe.requests.size() == request_count, "menu still active after removal")
		if menu != null:
			menu.hide()
		probe = null
		_expect(lifetime.get_ref() == null, "menu plugin retained after removal")

func _passive_motion(window: Window, position: Vector2) -> void:
	var event := InputEventMouseMotion.new()
	event.device = 512
	event.window_id = window.get_window_id()
	event.position = window.get_final_transform() * position
	event.global_position = event.position
	Input.parse_input_event(event)
	Input.flush_buffered_events()

func _motion(control: Control, local_position: Vector2) -> void:
	var position := control.get_global_transform_with_canvas() * local_position
	if OS.get_environment("GODOT_KOTLIN_PASSIVE_POINTER") == "1":
		_passive_motion(control.get_window(), position)
		return
	control.warp_mouse(local_position)
	var event := InputEventMouseMotion.new()
	event.position = position
	event.global_position = event.position
	control.get_viewport().push_input(event, true)

func _dismiss(control: Control) -> void:
	if OS.get_environment("GODOT_KOTLIN_PASSIVE_POINTER") == "1":
		var window := control.get_window()
		_passive_motion(window, Vector2(2, window.get_visible_rect().size.y - 2))
		return
	var event := InputEventMouseButton.new()
	event.button_index = MOUSE_BUTTON_LEFT
	event.position = Vector2(1, 1)
	event.global_position = event.position
	event.pressed = true
	control.get_viewport().push_input(event, true)
	event = event.duplicate()
	event.pressed = false
	control.get_viewport().push_input(event, true)

func _preview_ready(path: String, preview: Texture2D, _small: Texture2D, _data: Variant) -> void:
	if path == SAMPLE and preview != null:
		preview_count += 1

func _tooltip_called(lifetime: WeakRef) -> bool:
	var current: TooltipProbe = lifetime.get_ref()
	return current != null and not current.calls.is_empty()

func _check_tooltip(dock: Control, row: Dictionary) -> void:
	var control: Control = row.control
	for round_index in 2:
		var probe := TooltipProbe.new()
		var lifetime := weakref(probe)
		dock.add_resource_tooltip_plugin(probe)
		_motion(control, row.position)
		var called := await _wait_for(_tooltip_called.bind(lifetime))
		_expect(called, "tooltip callback absent")
		if called:
			var observed: Dictionary = probe.calls[-1]
			var tooltip: Control = probe.tooltip_ref.get_ref()
			_expect(observed.path == SAMPLE and observed.thread, "tooltip called outside expected path/thread")
			_expect(tooltip != null and tooltip.is_inside_tree() and tooltip.get_child(-1).text == TOOLTIP_LABEL,
				"tooltip did not adopt the returned base Control")
			print("FILESYSTEM_TOOLTIP round=", round_index, " metadata=", observed.metadata, " main=", observed.thread)
		_dismiss(control)
		var tooltip_ref := probe.tooltip_ref
		var dismissed := await _wait_for(func(): return tooltip_ref == null or tooltip_ref.get_ref() == null)
		_expect(dismissed, "tooltip Control retained after dismissal")
		dock.remove_resource_tooltip_plugin(probe)
		var count := probe.calls.size()
		_motion(control, row.position)
		await get_tree().create_timer(1).timeout
		_expect(probe.calls.size() == count, "tooltip called after removal")
		_dismiss(control)
		probe = null
		_expect(lifetime.get_ref() == null, "tooltip plugin retained after removal")
		if round_index == 0 and preview_count == 0:
			get_editor_interface().get_resource_previewer().queue_resource_preview(SAMPLE, self, "_preview_ready", null)
			var preview_ready := await _wait_for(func(): return preview_count == 1)
			_expect(preview_ready, "preview cache not filled")

func _kotlin_notes() -> String:
	var path := OS.get_environment("GODOT_KOTLIN_PIPELINE_LOG")
	return FileAccess.get_file_as_string(path) if FileAccess.file_exists(path) else ""

func _check_kotlin_tooltip(row: Dictionary) -> void:
	var control: Control = row.control
	for round_index in 2:
		var notes_before := _kotlin_notes()
		get_editor_interface().set_plugin_enabled(KOTLIN_ADDON, true)
		await _frames(5)
		_motion(control, row.position)
		var marker := func(): return control.find_child("KotlinTooltipParityLabel", true, false)
		var appeared := await _wait_for(func(): return marker.call() != null)
		_expect(appeared, "Kotlin tooltip did not appear")
		var tooltip_lifetime: WeakRef
		if appeared:
			var label: Label = marker.call()
			_expect(label.text == "Kotlin tooltip 32x16" and label.is_inside_tree(), "Kotlin tooltip dimensions or parent incorrect")
			tooltip_lifetime = weakref(label)
			var shot_dir := OS.get_environment("GODOT_KOTLIN_SHOT_DIR")
			if round_index == 0 and not shot_dir.is_empty():
				await RenderingServer.frame_post_draw
				var image := get_tree().root.get_texture().get_image()
				_expect(image != null and image.save_png(shot_dir.path_join("editor-filesystem-tooltip.png")) == OK,
					"could not capture the rendered Kotlin tooltip")
		_dismiss(control)
		var dismissed := await _wait_for(func(): return tooltip_lifetime == null or tooltip_lifetime.get_ref() == null)
		_expect(dismissed, "Kotlin tooltip Control retained after dismissal")
		get_editor_interface().set_plugin_enabled(KOTLIN_ADDON, false)
		await _frames(5)
		var notes_after := _kotlin_notes()
		_expect(notes_after.substr(notes_before.length()).contains("tooltip:res://sample.svg:Kotlin tooltip 32x16"),
			"Kotlin tooltip callback did not see cached dimensions")
		_motion(control, row.position)
		await get_tree().create_timer(1).timeout
		_expect(marker.call() == null and _kotlin_notes() == notes_after, "Kotlin tooltip callback after unregister")
		_dismiss(control)
		print("FILESYSTEM_KOTLIN_TOOLTIP round=", round_index, " dimensions=32x16 released=", dismissed)

func _run() -> void:
	var fs := get_editor_interface().get_resource_filesystem()
	var ready := await _wait_for(func(): return not fs.is_scanning() and ResourceLoader.exists(SAMPLE), 30000)
	_expect(ready, "sample not imported")
	var dock := get_editor_interface().get_file_system_dock()
	dock.navigate_to_path(SAMPLE)
	await _frames(10)
	var row := _row(dock)
	_expect(not row.is_empty(), "FileSystem dock sample row absent")
	if not row.is_empty():
		await _check_menu(dock, row)
		if DisplayServer.get_name() != "headless":
			dock.navigate_to_path(SAMPLE)
			await _frames(5)
			row = _row(dock)
			if row.is_empty():
				_expect(false, "FileSystem dock sample row absent before tooltip test")
			else:
				var original_mouse := get_tree().root.get_mouse_position()
				if OS.get_environment("GODOT_KOTLIN_PASSIVE_POINTER") == "1":
					# The stock dock reads cached metadata in its tooltip constructor.
					get_editor_interface().get_resource_previewer().queue_resource_preview(SAMPLE, self, "_preview_ready", null)
					_expect(await _wait_for(func(): return preview_count == 1), "preview cache not filled before hover")
				await _check_tooltip(dock, row)
				if OS.get_environment("GODOT_KOTLIN_TOOLTIP") == "1":
					await _check_kotlin_tooltip(row)
				if OS.get_environment("GODOT_KOTLIN_PASSIVE_POINTER") != "1":
					get_tree().root.warp_mouse(original_mouse)
	print("FILESYSTEM_PARITY_RESULT failures=", failures, " display=", DisplayServer.get_name(), " cached=", preview_count)
	get_tree().quit(0 if failures == 0 else 1)
