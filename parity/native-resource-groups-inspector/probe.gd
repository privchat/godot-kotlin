@tool
extends EditorPlugin

const INDEXED_ROWS := "@PROFILE@" == "indexed-resource-rows"
const ARRAY_ROWS := INDEXED_ROWS or "@PROFILE@" == "native-resource-rows"
const DETAIL := "INDEXED_RESOURCE_ROWS_INSPECTOR" if INDEXED_ROWS else ("NATIVE_RESOURCE_ROWS_INSPECTOR" if ARRAY_ROWS else "NATIVE_RESOURCE_GROUPS_INSPECTOR")
const TRACE := "CSHARP_" + DETAIL


func _rows() -> Array:
	if INDEXED_ROWS:
		return [
			[&"inspectorMeshes", -2147483648, 0, &"Mesh", BoxMesh.new(), SphereMesh.new(), true],
			[&"inspectorRequired", 2147483647, 0, &"Mesh", SphereMesh.new(), BoxMesh.new(), false],
		]
	if ARRAY_ROWS:
		return [
			[&"playlists", ^"Sound", 0, &"AudioStream", AudioStreamWAV.new(), AudioStreamWAV.new(), true],
			[&"textures", &"角色🎮", 0, &"Texture2D", GradientTexture2D.new(), GradientTexture2D.new(), false],
			[&"paths", ^"Stages", 0, &"Curve3D", Curve3D.new(), Curve3D.new(), false],
			[&"tiles", &"区域🎮", 0, &"PackedScene", PackedScene.new(), PackedScene.new(), true],
			[&"labels", "界面 🎮", 0, &"LabelSettings", LabelSettings.new(), LabelSettings.new(), true],
		]
	return [
		[&"animations", ^"Anim", &"walk", &"AnimationLibrary", AnimationLibrary.new(), AnimationLibrary.new(), true],
		[&"streams", &"day", ^"Speaker", &"AudioStream", AudioStreamWAV.new(), AudioStreamWAV.new(), true],
		[&"skins", &"Button", &"normal", &"StyleBox", StyleBoxFlat.new(), StyleBoxEmpty.new(), false],
		[&"scenes", ^"Room", ^"Slot", &"PackedScene", PackedScene.new(), PackedScene.new(), false],
		[&"fonts", "Button", "font", &"Font", SystemFont.new(), SystemFont.new(), true],
	]


func _enter_tree() -> void:
	_probe.call_deferred()


func _frames(count: int) -> void:
	for _index in count:
		await get_tree().process_frame


func _widget(where: Node, property: StringName) -> EditorProperty:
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


func _expected_hint(row: Array) -> String:
	if ARRAY_ROWS:
		return "%d:;28/23:24/17:%s" % [typeof(row[1]), row[3]]
	return "%d:;27/23:%d:;24/17:%s" % [typeof(row[1]), typeof(row[2]), row[3]]


func _hint(resource: Resource, row: Array) -> bool:
	for entry in resource.get_property_list():
		if entry.name == row[0]:
			var passed: bool = entry.type == TYPE_DICTIONARY and entry.hint == PROPERTY_HINT_TYPE_STRING \
				and entry.hint_string == _expected_hint(row)
			print(DETAIL + "_HINT property=", row[0], " hint=", entry.hint_string, " matched=", passed)
			return passed
	return false


func _matches(resource: Resource, row: Array, asset: Variant) -> bool:
	var groups: Variant = resource.get(row[0])
	var value_type := TYPE_ARRAY if ARRAY_ROWS else TYPE_DICTIONARY
	if not groups is Dictionary or groups.get_typed_key_builtin() != typeof(row[1]) \
			or groups.get_typed_value_builtin() != value_type or groups.size() != 1 or not groups.has(row[1]):
		return false
	var group: Variant = groups[row[1]]
	if ARRAY_ROWS:
		return group is Array and group.get_typed_builtin() == TYPE_OBJECT and group.get_typed_class_name() == row[3] \
			and group.size() == 2 and group[0] == asset and group[1] == row[4]
	return group is Dictionary and group.get_typed_key_builtin() == typeof(row[2]) \
		and group.get_typed_value_builtin() == TYPE_OBJECT and group.get_typed_value_class_name() == row[3] \
		and group.size() == 1 and group.has(row[2]) and group[row[2]] == asset


func _inner_editor(outer: EditorProperty) -> EditorProperty:
	_fold(outer)
	await _frames(3)
	var group := _widget(outer, &"indices/0")
	if group == null:
		return null
	_fold(group)
	await _frames(3)
	return _widget(group, &"indices/0")


func _edit_leaf(resource: Resource, row: Array, outer: EditorProperty, asset: Variant, previous: Variant) -> bool:
	var leaf := await _inner_editor(outer)
	if leaf == null:
		return false
	var picks := leaf.find_children("*", "EditorResourcePicker", true, false)
	var base_type: String = picks[0].get("base_type") if picks.size() == 1 else ""
	print(DETAIL + "_PICKER property=", row[0], " class=", base_type)
	if base_type != str(row[3]):
		return false
	var manager := get_undo_redo()
	var history_id := manager.get_object_history_id(resource)
	manager.clear_history(history_id, false)
	leaf.emit_changed(&"indices/0", asset)
	if not _matches(resource, row, asset):
		return false
	var history := manager.get_history_undo_redo(history_id)
	if history == null or not history.has_undo():
		return false
	history.undo()
	var undo := _matches(resource, row, previous)
	history.redo()
	await _frames(2)
	return undo and _matches(resource, row, asset)


func _probe() -> void:
	var script := load("@SCRIPT@") as Script
	var resource := Resource.new()
	if script == null:
		print(TRACE + "_RESULT failures=1")
		get_tree().quit(1)
		return
	resource.set_script(script)
	var rows := _rows()
	var seeded := true
	var metadata := true
	for row in rows:
		var inner: Variant
		if ARRAY_ROWS:
			inner = Array([row[4], row[4]], TYPE_OBJECT, row[3], null)
		else:
			inner = Dictionary({row[2]: row[4]}, typeof(row[2]), "", null, TYPE_OBJECT, row[3], null)
		var value_type := TYPE_ARRAY if ARRAY_ROWS else TYPE_DICTIONARY
		var outer := Dictionary({row[1]: inner}, typeof(row[1]), "", null, value_type, "", null)
		resource.set(row[0], outer)
		seeded = _matches(resource, row, row[4]) and seeded
		metadata = _hint(resource, row) and metadata
	EditorInterface.inspect_object(resource)
	await _frames(8)
	var guarded := true
	if INDEXED_ROWS and script.resource_path.get_extension() == "kt":
		var inspector := EditorInterface.get_inspector()
		guarded = _widget(inspector, &"alternatives") == null and _widget(inspector, &"requiredMeshes") == null
		print(DETAIL + "_LONG_KEYS_STORAGE_ONLY ", guarded)
	var ids: Array[int] = []
	var edited := guarded
	for row in rows:
		var outer := _widget(EditorInterface.get_inspector(), row[0])
		if outer == null:
			edited = false
			continue
		ids.append(outer.get_instance_id())
		edited = (await _edit_leaf(resource, row, outer, row[5], row[4])) and edited
		if row[6]:
			edited = (await _edit_leaf(resource, row, outer, null, row[5])) and edited
	EditorInterface.inspect_object(null)
	await _frames(4)
	var cleaned := ids.size() == rows.size() and ids.all(func(id: int): return not is_instance_id_valid(id))
	get_undo_redo().clear_history(get_undo_redo().get_object_history_id(resource), false)
	resource = null
	var passed := seeded and metadata and edited and cleaned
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
	print(TRACE + "_SHARED seeded=", seeded, " metadata=", metadata, " edited=", edited,
		" undo_redo=", edited, " widgets_released=", cleaned)
	print(TRACE + "_RESULT failures=", 0 if passed else 1)
	get_tree().quit(0 if passed else 1)
