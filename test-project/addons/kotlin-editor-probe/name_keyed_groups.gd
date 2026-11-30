extends RefCounted


func run(host) -> void:
	await host._frames(15)
	var script := load("res://scripts/kotlin_name_keyed_integer_groups.kt") as Script
	if script == null:
		push_error("Could not load the Kotlin StringName-keyed group fixture")
		host.get_tree().quit(1)
		return
	var resource := Resource.new()
	resource.set_script(script)
	var manager: EditorUndoRedoManager = host.get_undo_redo()
	EditorInterface.inspect_object(resource)
	await host._frames(30)
	var controls: Array[int] = []
	var checks := true
	var saved := {}
	for info: Dictionary in resource.get_property_list():
		var hint: String = info.hint_string
		if not hint.begins_with("godot_kotlin:group_stringname_"):
			continue
		var name: String = info.name
		var parts := hint.trim_prefix("godot_kotlin:group_").split("_")
		var nullable := parts[3] == "nullable"
		var unsigned_key := parts[1] == "ulong"
		var unsigned_cell := parts[2] == "ulong"
		var kind := "NameGroupMap" if nullable else "NonNullNameGroupMap"
		var widget: EditorProperty = host._inspector_property(name)
		var input := widget.find_child("KotlinExactInt64" + kind, true, false) as TextEdit if widget else null
		var apply := widget.find_child("KotlinApplyExactInt64" + kind, true, false) as Button if widget else null
		if input == null or apply == null:
			checks = false
			continue
		controls.append(input.get_instance_id())
		var initial: Variant = resource.get(name)
		var case_valid := true
		var expected_default := {&"默认": {9007199254740993: -9007199254740993}} if name == "longLongRequired" else {}
		case_valid = case_valid and initial == expected_default and script.get_property_default_value(name) == expected_default
		var key_text := "18446744073709551615" if unsigned_key else "9007199254740993"
		var value_text := "18446744073709551614" if unsigned_cell else "-9223372036854775808"
		var key: int = -1 if unsigned_key else 9007199254740993
		var value: int = -2 if unsigned_cell else -9223372036854775807 - 1
		var group_name := &"路径:🚀"
		var quoted := JSON.stringify(str(group_name))
		var expected := {group_name: {key: value, 0: null if nullable else 0}, &"empty": {}}
		var invalid_cell := "-1" if unsigned_cell else "9223372036854775808"
		for broken: String in [
			quoted + ": {0: " + invalid_cell + "}",
			quoted + ": {}\n" + quoted + ": {}",
			JSON.stringify("路".repeat(257)) + ": {0: 0}",
		]:
			input.text = broken
			apply.pressed.emit()
			case_valid = case_valid and resource.get(name) == initial
		input.text = "%s: {%s: %s, 0: %s}\n\"empty\": {}" % [
			quoted, key_text, value_text, "null" if nullable else "0"]
		apply.pressed.emit()
		var written: Variant = resource.get(name)
		var exact: bool = written is Dictionary and written == expected \
			and written.get_typed_key_builtin() == TYPE_STRING_NAME \
			and written[group_name].get_typed_key_builtin() == TYPE_INT \
			and written[group_name].get_typed_value_builtin() == (TYPE_NIL if nullable else TYPE_INT)
		case_valid = case_valid and exact
		var history := manager.get_history_undo_redo(manager.get_object_history_id(resource))
		if history == null or not history.has_undo():
			case_valid = false
		else:
			history.undo()
			case_valid = case_valid and resource.get(name) == initial
			history.redo()
			case_valid = case_valid and resource.get(name) == expected
		input.text = ""
		apply.pressed.emit()
		var empty: Variant = resource.get(name)
		case_valid = case_valid and empty is Dictionary and empty.is_empty() and empty.get_typed_key_builtin() == TYPE_STRING_NAME
		resource.set(name, written)
		saved[name] = expected
		if not case_valid:
			printerr("StringName group Inspector checks failed for ", name)
		checks = checks and case_valid
	var path := "user://editor-name-keyed-groups-%d.res" % OS.get_process_id()
	var success := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if success else null
	var removed := DirAccess.remove_absolute(path) == OK if success else false
	var persisted := loaded != null and removed and saved.size() == 8
	for name: String in saved:
		persisted = persisted and loaded.get(name) == saved[name]
	EditorInterface.inspect_object(null)
	await host._frames(8)
	var cleaned := controls.size() == 8 and controls.all(func(id: int) -> bool: return not is_instance_id_valid(id))
	print("EDITOR_NAME_KEYED_GROUPS cases=", controls.size(), " exact=", checks, " persisted=", persisted, " cleaned=", cleaned)
	host.get_tree().quit(0 if checks and persisted and cleaned else 1)
