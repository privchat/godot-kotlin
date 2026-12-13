@tool
extends EditorPlugin

const PROFILE := "@PROFILE@"
const TRACE := "@TRACE@"
const PATH_KEYS := PROFILE == "path-keyed-packed-polygons" or PROFILE == "path-keyed-navigation-tiles" \
	or PROFILE == "path-keyed-material-overrides" or PROFILE == "path-keyed-sprite-textures"
const KEY: Variant = ^"左/轮廓🎮" if PATH_KEYS else &"路🎮"
func _key(row: Array) -> Variant:
	return row[5] if row.size() > 5 else KEY


func _samples() -> Array:
	match PROFILE:
		"named-flat-packed-math":
			return [
				[&"outlines", TYPE_PACKED_VECTOR2_ARRAY, "PackedVector2Array",
					PackedVector2Array([Vector2(1, 2)]), PackedVector2Array([Vector2(3, -4)])],
				[&"routes", TYPE_PACKED_VECTOR3_ARRAY, "PackedVector3Array",
					PackedVector3Array([Vector3(1, 2, 3)]), PackedVector3Array([Vector3(4, -5, 6)])],
				[&"tangents", TYPE_PACKED_VECTOR4_ARRAY, "PackedVector4Array",
					PackedVector4Array([Vector4(1, 0, 0, -1)]), PackedVector4Array([Vector4(0, 0, 1, 1)])],
				[&"palettes", TYPE_PACKED_COLOR_ARRAY, "PackedColorArray",
					PackedColorArray([Color(2.0, 0.25, 0.5, 0.125)]), PackedColorArray([Color(0.25, 4.0, 0.5, 1.0)])],
			]
		"named-flat-packed-integrals":
			return [
				[&"chunks", TYPE_PACKED_BYTE_ARRAY, "PackedByteArray",
					PackedByteArray([0, 128, 255]), PackedByteArray([255, 127, 0])],
				[&"indices", TYPE_PACKED_INT32_ARRAY, "PackedInt32Array",
					PackedInt32Array([-2147483648, 2147483647]), PackedInt32Array([2147483647, -2147483648])],
				[&"identifiers", TYPE_PACKED_INT64_ARRAY, "PackedInt64Array",
					PackedInt64Array([9007199254740992, 9007199254740993]),
					PackedInt64Array([-9223372036854775807 - 1, 9223372036854775807])],
			]
		"named-flat-packed-floats":
			return [
				[&"blendWeights", TYPE_PACKED_FLOAT32_ARRAY, "PackedFloat32Array",
					PackedFloat32Array([0.25, 0.5]), PackedFloat32Array([0.75, -0.25])],
				[&"minima", TYPE_PACKED_FLOAT64_ARRAY, "PackedFloat64Array",
					PackedFloat64Array([0.0, -1.0]), PackedFloat64Array([1.0000000000000002, -2.0])],
				[&"maxima", TYPE_PACKED_FLOAT64_ARRAY, "PackedFloat64Array",
					PackedFloat64Array([2.0, 4.0]), PackedFloat64Array([1.0000000000000004, 8.0])],
			]
		"named-flat-packed-strings":
			return [
				[&"plurals", TYPE_PACKED_STRING_ARRAY, "PackedStringArray",
					PackedStringArray(["руна ✨", "руны ✨", "рун ✨"]),
					PackedStringArray(["новая руна 🌐", "новые руны 🌐", "новых рун 🌐"])],
			]
		"path-keyed-packed-polygons":
			return [
				[&"outlines", TYPE_PACKED_VECTOR2_ARRAY, "PackedVector2Array",
					PackedVector2Array([Vector2(1, 2), Vector2(3, 2), Vector2(3, 4)]),
					PackedVector2Array([Vector2(-1, 2), Vector2(3, 2), Vector2(3, -4)])],
				[&"vertexColors", TYPE_PACKED_COLOR_ARRAY, "PackedColorArray",
					PackedColorArray([Color(2.0, 0.25, 0.5, 0.125)]), PackedColorArray([Color(0.25, 4.0, 0.5, 1.0)])],
			]
		"path-keyed-navigation-tiles":
			var initial: Array[PackedInt32Array] = [PackedInt32Array([0, 1, 2])]
			var edited: Array[PackedInt32Array] = [PackedInt32Array([0, 1, 2]), PackedInt32Array([0, 2, 3])]
			return [
				[&"tileVertices", TYPE_PACKED_VECTOR3_ARRAY, "PackedVector3Array",
					PackedVector3Array([Vector3.ZERO, Vector3(0, 0, 4), Vector3(4, 0, 4)]),
					PackedVector3Array([Vector3.ZERO, Vector3(0, 0, 8), Vector3(8, 0, 8), Vector3(8, 0, 0)])],
				[&"tilePolygons", TYPE_ARRAY, "Array", initial, edited],
			]
		"path-keyed-material-overrides":
			var first := StandardMaterial3D.new()
			first.albedo_color = Color(0.25, 0.5, 1.0)
			var second := StandardMaterial3D.new()
			second.albedo_color = Color(1.0, 0.25, 0.5)
			return [[&"overrides", TYPE_OBJECT, "Material", first, second]]
		"path-keyed-sprite-textures":
			var first := GradientTexture2D.new()
			first.width = 32
			first.height = 16
			var second := GradientTexture2D.new()
			second.width = 64
			second.height = 32
			return [[&"textures", TYPE_OBJECT, "Texture2D", first, second]]
		"native-resource-maps":
			var first_box := StyleBoxFlat.new()
			first_box.content_margin_left = 12.0
			var second_box := StyleBoxFlat.new()
			second_box.content_margin_left = 24.0
			var first_shape := CircleShape2D.new()
			first_shape.radius = 5.0
			var second_shape := RectangleShape2D.new()
			second_shape.size = Vector2(16, 8)
			var first_scene := PackedScene.new()
			var second_scene := PackedScene.new()
			var node := Node2D.new()
			node.name = "First"
			first_scene.pack(node)
			node.name = "Second"
			second_scene.pack(node)
			node.free()
			var first_tiles := TileSet.new()
			first_tiles.tile_size = Vector2i(16, 16)
			var second_tiles := TileSet.new()
			second_tiles.tile_size = Vector2i(32, 32)
			var first_texture := GradientTexture2D.new()
			first_texture.width = 16
			var second_texture := GradientTexture2D.new()
			second_texture.width = 32
			return [
				[&"boxes", TYPE_OBJECT, "StyleBox", first_box, second_box, &"normal", true],
				[&"shapes", TYPE_OBJECT, "Shape2D", first_shape, second_shape, ^"主/Shape", true],
				[&"scenes", TYPE_OBJECT, "PackedScene", first_scene, second_scene, &"剧情🎮"],
				[&"tiles", TYPE_OBJECT, "TileSet", first_tiles, second_tiles, ^"地形"],
				[&"textures", TYPE_OBJECT, "Texture2D", first_texture, second_texture, "章节 🎮", true],
			]
		"named-animation-libraries":
			var first := AnimationLibrary.new()
			first.add_animation(&"Idle", Animation.new())
			var second := AnimationLibrary.new()
			second.add_animation(&"Walk", Animation.new())
			return [[&"libraries", TYPE_OBJECT, "AnimationLibrary", first, second]]
	return []


func _enter_tree() -> void:
	_probe.call_deferred()


func _frames(count: int) -> void:
	for _i in count:
		await get_tree().process_frame


func _widget(property: StringName) -> EditorProperty:
	for candidate in EditorInterface.get_inspector().find_children("*", "EditorProperty", true, false):
		if candidate.get_edited_property() == property:
			return candidate as EditorProperty
	return null


func _matches(resource: Resource, row: Array, sample: Variant) -> bool:
	var value: Variant = resource.get(row[0])
	var kind: int = row[1]
	var key_builtin := typeof(_key(row))
	if not value is Dictionary or value.get_typed_key_builtin() != key_builtin \
			or value.get_typed_value_builtin() != kind or value.size() != 1:
		return false
	var key: Variant = value.keys()[0]
	if typeof(key) != key_builtin or key != _key(row) or value[key] != sample:
		return false
	if kind == TYPE_OBJECT:
		return value.get_typed_value_class_name() == StringName(row[2])
	return kind != TYPE_ARRAY or value[key].get_typed_builtin() == sample.get_typed_builtin()


func _hint(resource: Resource, row: Array) -> bool:
	var key_builtin := typeof(_key(row))
	# GodotSharp encodes equivalent builtin metadata with numeric type/hint pairs.
	var numeric_hints := ["%d/0:;%d/0:" % [key_builtin, row[1]],
		"%d:;%d:" % [key_builtin, row[1]]]
	if row[1] == TYPE_OBJECT:
		numeric_hints = ["%d:;%d/%d:%s" % [key_builtin, TYPE_OBJECT, PROPERTY_HINT_RESOURCE_TYPE, row[2]],
			"%d/0:;%d/%d:%s" % [key_builtin, TYPE_OBJECT, PROPERTY_HINT_RESOURCE_TYPE, row[2]]]
	for info in resource.get_property_list():
		if info.name == row[0]:
			var named: bool = info.hint == PROPERTY_HINT_DICTIONARY_TYPE and info.hint_string == type_string(key_builtin) + ";" + str(row[2])
			var numeric: bool = info.hint == PROPERTY_HINT_TYPE_STRING and info.hint_string in numeric_hints
			var valid: bool = info.type == TYPE_DICTIONARY and (named or numeric)
			print("NAMED_PACKED_INSPECTOR_HINT field=", row[0], " metadata=", info.hint,
				" encoding=", info.hint_string, " valid=", valid)
			return valid
	return false


func _emit_row(widget: EditorProperty, sample: Variant) -> bool:
	if widget == null:
		return false
	for current in widget.find_children("*", "EditorProperty", true, false):
		if current.get_edited_property() == &"indices/0":
			current.emit_changed(&"indices/0", sample)
			return true
	return false


func _edit_row(resource: Resource, row: Array) -> Array:
	var widget: EditorProperty
	for _frame in range(200):
		widget = _widget(row[0])
		if widget != null:
			break
		await get_tree().process_frame
	if widget == null:
		return [false, false, 0]
	var widget_id := widget.get_instance_id()
	for child in widget.get_children():
		if child is Button and child.toggle_mode:
			child.button_pressed = true
			child.pressed.emit()
			break
	await _frames(4)
	var edited := _emit_row(widget, row[4]) and _matches(resource, row, row[4])
	var manager := get_undo_redo()
	var history_id := manager.get_object_history_id(resource)
	var history := manager.get_history_undo_redo(history_id)
	var undo_redo := false
	if edited and history != null and history.has_undo():
		history.undo()
		undo_redo = _matches(resource, row, row[3])
		history.redo()
		undo_redo = undo_redo and _matches(resource, row, row[4])
	if undo_redo and (PROFILE == "path-keyed-sprite-textures" or (row.size() > 6 and row[6])):
		# The editor may merge successive edits of the same slot into one undo action.
		manager.clear_history(history_id, false)
		await _frames(4)
		undo_redo = _emit_row(_widget(row[0]), null) and _matches(resource, row, null)
		history = manager.get_history_undo_redo(history_id)
		undo_redo = undo_redo and history != null and history.has_undo()
		if undo_redo:
			history.undo()
			undo_redo = _matches(resource, row, row[4])
			history.redo()
			undo_redo = _matches(resource, row, null) and undo_redo
			history.undo()
			undo_redo = _matches(resource, row, row[4]) and undo_redo
	return [edited, undo_redo, widget_id]


func _probe() -> void:
	var script := load("@SCRIPT@") as Script
	var resource := Resource.new()
	if script == null or _samples().is_empty():
		print(TRACE + "_RESULT failures=1")
		get_tree().quit(1)
		return
	resource.set_script(script)
	var seeded := true
	var metadata := true
	var samples := _samples()
	for row in samples:
		var value_class := str(row[2]) if row[1] == TYPE_OBJECT else ""
		var key: Variant = _key(row)
		resource.set(row[0], Dictionary({key: row[3]}, typeof(key), "", null, row[1], StringName(value_class), null))
		seeded = seeded and _matches(resource, row, row[3])
		metadata = metadata and _hint(resource, row)
	EditorInterface.inspect_object(resource)
	var ids: Array[int] = []
	var edited := true
	var undo_redo := true
	for row in samples:
		var result := await _edit_row(resource, row)
		edited = edited and result[0]
		undo_redo = undo_redo and result[1]
		ids.append(result[2])
	for row in samples:
		edited = edited and _matches(resource, row, row[4])
	EditorInterface.inspect_object(null)
	await _frames(4)
	var cleaned := ids.all(func(id: int): return id != 0 and not is_instance_id_valid(id))
	get_undo_redo().clear_history(get_undo_redo().get_object_history_id(resource), false)
	resource = null
	var passed := seeded and metadata and edited and undo_redo and cleaned
	var filesystem := EditorInterface.get_resource_filesystem()
	var quiet_frames := 0
	var deadline := Time.get_ticks_msec() + 12000
	while quiet_frames < 120 and Time.get_ticks_msec() < deadline:
		await get_tree().process_frame
		quiet_frames = 0 if filesystem.is_scanning() else quiet_frames + 1
	passed = passed and quiet_frames == 120
	print(TRACE + "_SHARED seeded=", seeded, " metadata=", metadata,
		" edited=", edited, " undo_redo=", undo_redo, " widgets_released=", cleaned)
	print(TRACE + "_RESULT failures=", 0 if passed else 1)
	get_tree().quit(0 if passed else 1)
