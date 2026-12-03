extends RefCounted


func run(host) -> void:
	await host._frames(15)
	var script := load("res://scripts/kotlin_weight_profiles.kt") as Script
	if script == null:
		push_error("Could not load the Kotlin StringName weight profile fixture")
		host.get_tree().quit(1)
		return
	var resource := Resource.new()
	resource.set_script(script)
	var manager: EditorUndoRedoManager = host.get_undo_redo()
	EditorInterface.inspect_object(resource)
	await host._frames(30)
	var controls: Array[int] = []
	var checks := true
	var undo := true
	var redo := true
	var saved := {}
	for info: Dictionary in resource.get_property_list():
		var hint: String = info.hint_string
		var indexed := hint.begins_with("godot_kotlin:group_long_long_double_")
		var plain_text := hint.begins_with("godot_kotlin:group_string_long_double_")
		if not indexed and not plain_text and not hint.begins_with("godot_kotlin:group_stringname_"):
			continue
		var name: String = info.name
		var parts := hint.trim_prefix("godot_kotlin:group_").split("_")
		var nullable := parts[3] == "nullable"
		var kind := ("" if nullable else "NonNull") + ("KeyGroupMap" if indexed else ("GroupMap" if plain_text else "NameGroupMap"))
		var widget: EditorProperty = host._inspector_property(name)
		var input := widget.find_child("KotlinValue" + kind, true, false) as TextEdit if widget else null
		var apply := widget.find_child("KotlinApplyValue" + kind, true, false) as Button if widget else null
		if input == null or apply == null:
			checks = false
			continue
		controls.append(input.get_instance_id())
		var initial: Variant = resource.get(name)
		var case_valid := true
		var expected_default: Dictionary = {}
		if name == "weights":
			expected_default = {&"默认🎮": {9007199254740993: 0.5}}
		elif name == "indexedWeights":
			expected_default = {9007199254740993: {-9007199254740993: 0.5}}
		elif name == "textWeights":
			expected_default = {"读取:🚀": {9007199254740993: 0.5}}
		case_valid = case_valid and initial == expected_default and script.get_property_default_value(name) == expected_default
		var group_name: Variant = 9007199254740993 if indexed else ("路径:🚀" if plain_text else &"路径:🚀")
		var empty_group: Variant = 9007199254740992 if indexed else ("empty" if plain_text else &"empty")
		var quoted := str(group_name) if indexed else JSON.stringify(str(group_name))
		var empty_key := str(empty_group) if indexed else JSON.stringify(str(empty_group))
		var key_type := TYPE_INT if indexed else (TYPE_STRING if plain_text else TYPE_STRING_NAME)
		var expected := {group_name: {9007199254740993: 0.125, 0: null if nullable else -0.0}, empty_group: {}}
		for broken: String in [
			quoted + ": {0: 1e999}",
			quoted + ": {0: NaN}",
			quoted + ": {9007199254740993: 1.0, 9007199254740993: 3.0}",
			quoted + ": {}\n" + quoted + ": {}",
			("9223372036854775808" if indexed else ("unquoted" if plain_text else JSON.stringify("路".repeat(257)))) + ": {0: 0.0}",
		]:
			input.text = broken
			apply.pressed.emit()
			case_valid = case_valid and resource.get(name) == initial
		input.text = "%s: {9007199254740993: 0.125, 0: %s}\n%s: {}" % [quoted, "null" if nullable else "-0.0", empty_key]
		apply.pressed.emit()
		var written: Variant = resource.get(name)
		var exact: bool = written is Dictionary and written == expected \
			and written.get_typed_key_builtin() == key_type and written.get_typed_value_builtin() == TYPE_DICTIONARY \
			and written[group_name].get_typed_key_builtin() == TYPE_INT \
			and written[group_name].get_typed_value_builtin() == (TYPE_NIL if nullable else TYPE_FLOAT)
		case_valid = case_valid and exact
		if exact and not nullable:
			var signed_zero := PackedByteArray()
			signed_zero.resize(8)
			signed_zero.encode_double(0, written[group_name][0])
			case_valid = case_valid and signed_zero[7] == 128
		var history := manager.get_history_undo_redo(manager.get_object_history_id(resource))
		if history == null or not history.has_undo():
			undo = false
			redo = false
		else:
			history.undo()
			undo = undo and resource.get(name) == initial
			history.redo()
			redo = redo and resource.get(name) == expected
		input.text = ""
		apply.pressed.emit()
		var empty: Variant = resource.get(name)
		case_valid = case_valid and empty is Dictionary and empty.is_empty() and empty.get_typed_key_builtin() == key_type
		resource.set(name, written)
		saved[name] = expected
		if not case_valid:
			printerr("Weight profile Inspector checks failed for ", name)
		checks = checks and case_valid
	var path := "user://editor-named-weight-profiles-%d.res" % OS.get_process_id()
	var success := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if success else null
	var removed := DirAccess.remove_absolute(path) == OK if success else false
	var persisted := loaded != null and removed and saved.size() == 6
	for name: String in saved:
		persisted = persisted and loaded.get(name) == saved[name]
	EditorInterface.inspect_object(null)
	await host._frames(8)
	var cleaned := controls.size() == 6 and controls.all(func(id: int) -> bool: return not is_instance_id_valid(id))
	print("EDITOR_NAMED_WEIGHT_PROFILES cases=", controls.size(), " exact=", checks, " undo=", undo,
		" redo=", redo, " persisted=", persisted, " cleaned=", cleaned)
	host.get_tree().quit(0 if checks and undo and redo and persisted and cleaned else 1)
