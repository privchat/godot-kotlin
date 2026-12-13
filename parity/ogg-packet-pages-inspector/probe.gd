@tool
extends EditorPlugin

const TRACE := "CSHARP_OGG_PACKET_PAGES_INSPECTOR"
const PROPERTY := &"pages"


func _enter_tree() -> void:
	_probe.call_deferred()


func _frames(count: int) -> void:
	for _index in count:
		await get_tree().process_frame


func _item(where: Node, property: StringName) -> EditorProperty:
	for candidate in where.find_children("*", "EditorProperty", true, false):
		if candidate.get_edited_property() == property:
			return candidate as EditorProperty
	return null


func _fold(widget: EditorProperty) -> void:
	for child in widget.get_children():
		if child is Button and child.toggle_mode:
			if not child.button_pressed:
				child.button_pressed = true
				child.pressed.emit()
			return


func _matches(resource: Resource, first: PackedByteArray) -> bool:
	var pages: Variant = resource.get(PROPERTY)
	return pages is Array and pages.get_typed_builtin() == TYPE_ARRAY and pages.size() == 2 \
		and pages[0].get_typed_builtin() == TYPE_PACKED_BYTE_ARRAY and pages[0] == [first, PackedByteArray([9])] \
		and pages[1].get_typed_builtin() == TYPE_PACKED_BYTE_ARRAY and pages[1].is_empty()


func _probe() -> void:
	var script := load("@SCRIPT@") as Script
	var holder := Resource.new()
	if script == null:
		print(TRACE + "_RESULT failures=1")
		get_tree().quit(1)
		return
	holder.set_script(script)
	var first := PackedByteArray([0, 127, 128, 255])
	var edited_value := PackedByteArray([255, 7, 0])
	var seeded: Array[Array] = [Array([first, PackedByteArray([9])], TYPE_PACKED_BYTE_ARRAY, "", null),
		Array([], TYPE_PACKED_BYTE_ARRAY, "", null)]
	holder.set(PROPERTY, seeded)
	var initialized := _matches(holder, first)
	var metadata := false
	for info in holder.get_property_list():
		if info.name == PROPERTY:
			metadata = info.type == TYPE_ARRAY and info.hint == PROPERTY_HINT_TYPE_STRING and info.hint_string == "28/23:29:"
	EditorInterface.inspect_object(holder)
	await _frames(8)
	var top := _item(EditorInterface.get_inspector(), PROPERTY)
	var widget_id := top.get_instance_id() if top != null else 0
	var leaf: EditorProperty
	if top != null:
		_fold(top)
		await _frames(3)
		var row := _item(top, &"indices/0")
		if row != null:
			_fold(row)
			await _frames(3)
			leaf = _item(row, &"indices/0")
	var edited := false
	var reversible := false
	var manager := get_undo_redo()
	var history_id := manager.get_object_history_id(holder)
	if leaf != null:
		leaf.emit_changed(&"indices/0", edited_value)
		edited = _matches(holder, edited_value)
		var history := manager.get_history_undo_redo(history_id)
		if history != null and history.has_undo():
			history.undo()
			var undone := _matches(holder, first)
			history.redo()
			reversible = undone and _matches(holder, edited_value)
	EditorInterface.inspect_object(null)
	await _frames(4)
	manager.clear_history(history_id, false)
	holder = null
	var cleaned := widget_id != 0 and not is_instance_id_valid(widget_id)
	var passed := initialized and metadata and edited and reversible and cleaned
	# Short probes can finish before the initial asset scan. Preserve the widget
	# release assertion above and fail if the editor never becomes idle.
	var filesystem := EditorInterface.get_resource_filesystem()
	var quiet_frames := 0
	var deadline := Time.get_ticks_msec() + 12000
	while quiet_frames < 120 and Time.get_ticks_msec() < deadline:
		await get_tree().process_frame
		quiet_frames = 0 if filesystem.is_scanning() else quiet_frames + 1
	passed = passed and quiet_frames == 120
	print("INSPECTOR_SCAN_IDLE frames=", quiet_frames)
	print(TRACE + "_SHARED seeded=", initialized, " metadata=", metadata, " edited=", edited,
		" undo_redo=", reversible, " widgets_released=", cleaned)
	print(TRACE + "_RESULT failures=", 0 if passed else 1)
	get_tree().quit(0 if passed else 1)
