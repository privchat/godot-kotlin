extends SceneTree

const SOURCE := "res://scripts/kotlin_named_packed_resources.kt"


func _initialize() -> void:
	_probe.call_deferred()


func _matches(value: Variant, expected: Dictionary, packed: int) -> bool:
	if not value is Dictionary or value.get_typed_key_builtin() != TYPE_STRING_NAME \
			or value.get_typed_value_builtin() != TYPE_ARRAY or value != expected:
		return false
	for rows: Array in value.values():
		if rows.get_typed_builtin() != packed:
			return false
	return true


func _descriptor(property: String, method: String, rows: Array, packed: int, invalid_row: Variant) -> Array:
	var expected: Dictionary[StringName, Array] = {&"主项": rows}
	return [property, method, packed, expected, invalid_row]


func _cases() -> Array:
	var f32: Array[PackedFloat32Array] = [PackedFloat32Array([0.0, 10.0]), PackedFloat32Array()]
	var f64: Array[PackedFloat64Array] = [PackedFloat64Array([0.0, 2.0])]
	var v2: Array[PackedVector2Array] = [PackedVector2Array([Vector2.ZERO, Vector2(3, 4)])]
	var v4: Array[PackedVector4Array] = [PackedVector4Array([Vector4(1, 0, 0, 1), Vector4(0, 1, 0, -1), Vector4(-1, 0, 0, 1)])]
	var colors: Array[PackedColorArray] = [PackedColorArray([Color(2, 0, 0, 0.5), Color(0, 2, 0, 1)])]
	var strings: Array[PackedStringArray] = [PackedStringArray(["CONTINUE", "继续🚀"])]
	return [
		_descriptor("float32Groups", "echo_float32", f32, TYPE_PACKED_FLOAT32_ARRAY, PackedFloat32Array([INF])),
		_descriptor("float64Groups", "echo_float64", f64, TYPE_PACKED_FLOAT64_ARRAY, PackedFloat64Array([INF])),
		_descriptor("vector2Groups", "echo_vector2", v2, TYPE_PACKED_VECTOR2_ARRAY, PackedVector2Array([Vector2(INF, 0)])),
		_descriptor("vector4Groups", "echo_vector4", v4, TYPE_PACKED_VECTOR4_ARRAY, PackedVector4Array([Vector4(INF, 0, 0, 1)])),
		_descriptor("colorGroups", "echo_color", colors, TYPE_PACKED_COLOR_ARRAY, PackedColorArray([Color(INF, 0, 0, 1)])),
		_descriptor("stringGroups", "echo_string", strings, TYPE_PACKED_STRING_ARRAY, PackedStringArray(["路".repeat(1025)])),
	]


func _snapshots(resource: Resource, cases: Array) -> bool:
	var properties := resource.get_property_list()
	var ok := true
	for row: Array in cases:
		var field: String = row[0]
		var expected: Dictionary = row[3]
		var packed: int = row[2]
		var defaults := _matches(resource.get(field), {}, packed)
		var exported := properties.any(func(info: Dictionary) -> bool:
			return info.name == field and info.type == TYPE_DICTIONARY \
				and (info.usage & PROPERTY_USAGE_STORAGE) != 0 and (info.usage & PROPERTY_USAGE_EDITOR) != 0)
		var input := expected.duplicate(true)
		var output: Variant = resource.call(row[1], input)
		resource.set(field, input)
		input[&"主项"].clear()
		var read: Variant = resource.get(field)
		var detached := _matches(read, expected, packed) and _matches(output, expected, packed)
		if detached:
			read[&"主项"].clear()
			detached = _matches(resource.get(field), expected, packed)
		ok = defaults and exported and detached and ok
	return ok


func _round_trip(resource: Resource, cases: Array, extension: String) -> bool:
	var path := "user://named-packed-resources-%d.%s" % [OS.get_process_id(), extension]
	if ResourceSaver.save(resource, path) != OK:
		return false
	var copy := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var removed := DirAccess.remove_absolute(path) == OK
	if not removed or copy == null:
		return false
	for row: Array in cases:
		if not _matches(copy.get(row[0]), row[3], row[2]):
			return false
	return true


func _animate(resource: Resource) -> bool:
	var animation := Animation.new()
	var from_times: PackedFloat64Array = resource.get("float64Groups")[&"主项"][0]
	var from_values: PackedFloat32Array = resource.get("float32Groups")[&"主项"][0]
	var track := animation.add_track(Animation.TYPE_VALUE)
	animation.length = 2
	for index in range(from_times.size()):
		animation.track_insert_key(track, from_times[index], from_values[index])
	return absf(animation.value_track_interpolate(track, 1.0) - 5.0) < 0.01


func _outline(resource: Resource) -> bool:
	var curve := Curve2D.new()
	for point: Vector2 in resource.get("vector2Groups")[&"主项"][0]:
		curve.add_point(point)
	return curve.point_count == 2 and absf(curve.get_baked_length() - 5.0) < 0.25


func _tangents(resource: Resource) -> bool:
	var packed := PackedFloat32Array()
	for cell: Vector4 in resource.get("vector4Groups")[&"主项"][0]:
		packed.append_array(PackedFloat32Array([cell.x, cell.y, cell.z, cell.w]))
	var surface := []
	surface.resize(Mesh.ARRAY_MAX)
	surface[Mesh.ARRAY_VERTEX] = PackedVector3Array([Vector3.ZERO, Vector3(2, 0, 0), Vector3(0, 2, 0)])
	surface[Mesh.ARRAY_NORMAL] = PackedVector3Array([Vector3.BACK, Vector3.BACK, Vector3.BACK])
	surface[Mesh.ARRAY_TANGENT] = packed
	var importer := ImporterMesh.new()
	importer.add_surface(Mesh.PRIMITIVE_TRIANGLES, surface)
	var mesh := importer.get_mesh()
	if mesh == null or mesh.get_surface_count() != 1:
		return false
	var actual: PackedFloat32Array = mesh.surface_get_arrays(0)[Mesh.ARRAY_TANGENT]
	if actual.size() != packed.size():
		return false
	for i in range(actual.size()):
		if absf(actual[i] - packed[i]) > 0.001:
			return false
	return true


func _gradient(resource: Resource) -> bool:
	var gradient := Gradient.new()
	gradient.colors = resource.get("colorGroups")[&"主项"][0]
	var midpoint := gradient.sample(0.5)
	return midpoint.is_equal_approx(Color(1, 1, 0, 0.75))


func _translate(resource: Resource) -> bool:
	var translation := Translation.new()
	var row: PackedStringArray = resource.get("stringGroups")[&"主项"][0]
	translation.add_message(StringName(row[0]), StringName(row[1]))
	return translation.get_message(&"CONTINUE") == &"继续🚀"


func _binary_precision(resource: Resource, cases: Array) -> bool:
	var prior: Variant = resource.get("float64Groups")
	var exact_rows: Array[PackedFloat64Array] = [PackedFloat64Array([1.0000000000000002])]
	var exact: Dictionary[StringName, Array] = {&"精度": exact_rows}
	var echoed: Variant = resource.call("echo_float64", exact)
	resource.set("float64Groups", exact)
	var record: Array = cases[1].duplicate()
	record[3] = exact
	var passed: bool = _matches(echoed, exact, TYPE_PACKED_FLOAT64_ARRAY) and echoed[&"精度"][0][0] > 1.0 \
		and _round_trip(resource, [record], "res")
	resource.set("float64Groups", prior)
	return passed


func _limits(resource: Resource, cases: Array) -> bool:
	var ok := true
	for row: Array in cases:
		var expected: Dictionary = row[3]
		var typed_limit: Dictionary[StringName, Array] = {StringName("路".repeat(256)): expected[&"主项"]}
		ok = _matches(resource.call(row[1], typed_limit), typed_limit, row[2]) and ok
		for invalid: Dictionary in [
			{"wrong-key": expected[&"主项"]},
			{&"wrong-row": [PackedInt32Array()]},
			{&"bad-element": [row[4]]},
		]:
			ok = resource.callv(row[1], [invalid]) == null and ok
			resource.set(row[0], invalid)
			ok = _matches(resource.get(row[0]), expected, row[2]) and ok
		ok = _matches(resource.property_get_revert(row[0]), {}, row[2]) and ok
		resource.set(row[0], {})
		ok = _matches(resource.get(row[0]), {}, row[2]) and ok
	print("NAMED_PACKED_RESOURCES_KOTLIN exact_limits_and_refusals=", ok)
	return ok


func _probe() -> void:
	if not ResourceLoader.exists(SOURCE):
		print("NAMED_PACKED_RESOURCES_RESULT failures=1")
		quit(1)
		return
	var script := load(SOURCE) as Script
	var resource := script.new() as Resource if script and script.can_instantiate() else null
	if resource == null or not resource.has_method("echo_float32"):
		print("NAMED_PACKED_RESOURCES_RESULT failures=1")
		quit(1)
		return
	var cases := _cases()
	var typed := _snapshots(resource, cases)
	var animation := typed and _animate(resource)
	var outline := typed and _outline(resource)
	var tangents := typed and _tangents(resource)
	var gradient := typed and _gradient(resource)
	var translation := typed and _translate(resource)
	var text := _round_trip(resource, cases, "tres")
	var binary := _round_trip(resource, cases, "res")
	var precision := _binary_precision(resource, cases)
	var limits := true if "--shared" in OS.get_cmdline_user_args() else _limits(resource, cases)
	var weak: WeakRef = weakref(resource)
	resource = null
	if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
		var gc := Node.new()
		gc.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _frame in range(3):
			gc.call("CollectWrappers")
			await process_frame
		gc.free()
	await process_frame
	var released := weak.get_ref() == null
	print("NAMED_PACKED_RESOURCES_SHARED typed=", typed, " animation=", animation, " outline=", outline,
		" tangents=", tangents, " gradient=", gradient, " translation=", translation, " text=", text,
		" binary=", binary, " precision=", precision, " released=", released)
	var passed := typed and animation and outline and tangents and gradient and translation \
		and text and binary and precision and released and limits
	print("NAMED_PACKED_RESOURCES_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
