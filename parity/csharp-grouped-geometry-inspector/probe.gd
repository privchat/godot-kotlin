@tool
extends EditorPlugin


func _enter_tree() -> void:
	_probe.call_deferred()


func _frames(count: int) -> void:
	for _frame in range(count):
		await get_tree().process_frame


func _widget(name: StringName) -> EditorProperty:
	for property in EditorInterface.get_inspector().find_children("*", "EditorProperty", true, false):
		if property.get_edited_property() == name:
			return property as EditorProperty
	return null


func _matches(resource: Resource, name: StringName, expected: Array) -> bool:
	var value: Variant = resource.get(name)
	if not value is Dictionary or value.get_typed_key_builtin() != TYPE_STRING \
			or value.get_typed_value_builtin() != TYPE_ARRAY or value.size() != 1:
		return false
	var rows: Variant = value.get("geometry")
	return rows is Array and rows.get_typed_builtin() == expected.get_typed_builtin() and rows == expected


func _change_rows(resource: Resource, name: StringName, initial: Array, replacement: Array) -> bool:
	var seeded := _matches(resource, name, initial)
	var widget: EditorProperty
	for _frame in range(300):
		widget = _widget(name)
		if widget != null:
			break
		await get_tree().process_frame
	var emitted := false
	var edited := false
	var restored := false
	var reapplied := false
	if widget != null:
		for child in widget.get_children():
			if child is Button and child.toggle_mode:
				child.button_pressed = true
				child.pressed.emit()
				break
		await _frames(4)
		for row in widget.find_children("*", "EditorProperty", true, false):
			if row.get_edited_property() == &"indices/0":
				row.emit_changed(&"indices/0", replacement)
				emitted = true
				break
		edited = _matches(resource, name, replacement)
		var manager := get_undo_redo()
		var history := manager.get_history_undo_redo(manager.get_object_history_id(resource))
		if history != null and history.has_undo():
			history.undo()
			restored = _matches(resource, name, initial)
			history.redo()
			reapplied = _matches(resource, name, replacement)
	print("CSHARP_GROUPED_GEOMETRY_INSPECTOR_EDIT property=", name, " seeded=", seeded,
		" emitted=", emitted, " edited=", edited, " undo=", restored, " redo=", reapplied)
	return seeded and emitted and edited and restored and reapplied


func _probe() -> void:
	var script := load("@SCRIPT@") as Script
	if script == null:
		print("CSHARP_GROUPED_GEOMETRY_INSPECTOR_RESULT failures=1")
		get_tree().quit(1)
		return
	var resource := Resource.new()
	resource.set_script(script)
	var outlines: Array[PackedVector2Array] = [PackedVector2Array([Vector2(2, 1)])]
	var new_outlines: Array[PackedVector2Array] = [
		PackedVector2Array([Vector2(-2, 1), Vector2(0, 6)]), PackedVector2Array(),
	]
	var tangents: Array[PackedVector4Array] = [PackedVector4Array([Vector4(1, 0, 0, 1)])]
	var new_tangents: Array[PackedVector4Array] = [
		PackedVector4Array([Vector4(0, 1, 0, -1)]), PackedVector4Array(),
	]
	var outline_property := &"groupedOutlines"
	var tangent_property := &"groupedTangents"
	var outline_property_value: Dictionary[String, Array] = {"geometry": outlines}
	var tangent_property_value: Dictionary[String, Array] = {"geometry": tangents}
	resource.set(outline_property, outline_property_value)
	resource.set(tangent_property, tangent_property_value)
	EditorInterface.inspect_object(resource)
	var outlined := await _change_rows(resource, outline_property, outlines, new_outlines)
	var untouched := _matches(resource, tangent_property, tangents)
	var adjusted := await _change_rows(resource, tangent_property, tangents, new_tangents)
	untouched = untouched and _matches(resource, outline_property, new_outlines)
	var previous := PackedInt64Array()
	for name in [outline_property, tangent_property]:
		var widget := _widget(name)
		if widget != null:
			previous.append(widget.get_instance_id())
	EditorInterface.inspect_object(null)
	await _frames(4)
	var cleaned := previous.size() == 2
	for instance_id in previous:
		cleaned = cleaned and not is_instance_id_valid(instance_id)
	var passed := outlined and adjusted and untouched and cleaned
	print("CSHARP_GROUPED_GEOMETRY_INSPECTOR_CLEANUP independent=", untouched, " cleaned=", cleaned)
	print("CSHARP_GROUPED_GEOMETRY_INSPECTOR_RESULT failures=", 0 if passed else 1)
	get_tree().quit(0 if passed else 1)
