@tool
extends EditorPlugin


func _enter_tree() -> void:
	_probe.call_deferred()


func _frames(count: int) -> void:
	for _frame in range(count):
		await get_tree().process_frame


func _property_widget() -> EditorProperty:
	for property in EditorInterface.get_inspector().find_children("*", "EditorProperty", true, false):
		if property.get_edited_property() == &"groupedPaths":
			return property as EditorProperty
	return null


func _matches(resource: Resource, expected: Array) -> bool:
	var value: Variant = resource.get("groupedPaths")
	if not value is Dictionary or value.get_typed_key_builtin() != TYPE_STRING \
			or value.get_typed_value_builtin() != TYPE_ARRAY or value.size() != 1:
		return false
	var segments: Variant = value.get("route")
	return segments is Array and segments.get_typed_builtin() == TYPE_PACKED_VECTOR3_ARRAY \
		and segments == expected


func _probe() -> void:
	var script := load("@SCRIPT@") as Script
	var resource := Resource.new()
	if script == null:
		print("CSHARP_GROUPED_PATHS_INSPECTOR_RESULT failures=1")
		get_tree().quit(1)
		return
	resource.set_script(script)
	var initial: Array[PackedVector3Array] = [PackedVector3Array([Vector3(1, 2, 3)])]
	var replacement: Array[PackedVector3Array] = [
		PackedVector3Array([Vector3(-1, 0, 5), Vector3(0, 2, 5)]), PackedVector3Array(),
	]
	var dictionary: Dictionary[String, Array] = {"route": initial}
	resource.set("groupedPaths", dictionary)
	var seeded := _matches(resource, initial)
	EditorInterface.inspect_object(resource)
	var widget: EditorProperty
	for _frame in range(300):
		widget = _property_widget()
		if widget != null:
			break
		await get_tree().process_frame
	var edited := false
	var undo_redo := false
	var widget_id := widget.get_instance_id() if widget else 0
	if widget:
		for child in widget.get_children():
			if child is Button and child.toggle_mode:
				child.button_pressed = true
				child.pressed.emit()
				break
		await _frames(4)
		for row in widget.find_children("*", "EditorProperty", true, false):
			if row.get_edited_property() == &"indices/0":
				row.emit_changed(&"indices/0", replacement)
				break
		edited = _matches(resource, replacement)
		var manager := get_undo_redo()
		var history := manager.get_history_undo_redo(manager.get_object_history_id(resource))
		if history != null and history.has_undo():
			history.undo()
			undo_redo = _matches(resource, initial)
			history.redo()
			undo_redo = undo_redo and _matches(resource, replacement)
	EditorInterface.inspect_object(null)
	await _frames(4)
	var cleaned := widget_id != 0 and not is_instance_id_valid(widget_id)
	var passed := seeded and edited and undo_redo and cleaned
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
	print("CSHARP_GROUPED_PATHS_INSPECTOR_SHARED seeded=", seeded, " edited=", edited,
		" undo_redo=", undo_redo, " cleaned=", cleaned)
	print("CSHARP_GROUPED_PATHS_INSPECTOR_RESULT failures=", 0 if passed else 1)
	get_tree().quit(0 if passed else 1)
