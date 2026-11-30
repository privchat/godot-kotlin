extends SceneTree


func _initialize() -> void:
	_probe.call_deferred()


func _same_groups(value: Variant, expected: Dictionary) -> bool:
	if not value is Dictionary or value.get_typed_key_builtin() != TYPE_STRING \
			or value.get_typed_value_builtin() != TYPE_ARRAY or value.size() != expected.size():
		return false
	for key in expected:
		var segments: Variant = value.get(key)
		if not segments is Array or segments.get_typed_builtin() != TYPE_PACKED_VECTOR3_ARRAY \
				or segments != expected[key]:
			return false
	return true


func _roundtrip(resource: Resource, expected: Dictionary, extension: String) -> bool:
	var path := "user://grouped-3d-paths-%d.%s" % [OS.get_process_id(), extension]
	if ResourceSaver.save(resource, path) != OK:
		return false
	var copy := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var removed := DirAccess.remove_absolute(path) == OK
	return removed and copy != null and _same_groups(copy.get("groupedPaths"), expected)


func _probe() -> void:
	var script := load("res://scripts/kotlin_grouped_paths_3d.kt") as Script
	var resource := script.new() as Resource if script and script.can_instantiate() else null
	if resource == null or not resource.has_method("echo_groups"):
		print("GROUPED_3D_PATHS_RESULT failures=1")
		quit(1)
		return
	var path := PackedVector3Array([Vector3.ZERO, Vector3(3, 4, 0), Vector3(3, 4, 5)])
	var alternate := PackedVector3Array([Vector3(9, 8, 7)])
	var segments: Array[PackedVector3Array] = [path, alternate, PackedVector3Array()]
	var empty: Array[PackedVector3Array] = []
	var expected := {"楼🎮": segments, "empty": empty}
	var defaults := _same_groups(resource.get("groupedPaths"), {})
	var metadata := resource.get_property_list().any(func(info: Dictionary) -> bool:
		return info.name == &"groupedPaths" and info.type == TYPE_DICTIONARY \
			and (info.usage & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) \
			== (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR))
	var original := expected.duplicate(true)
	var methods := _same_groups(resource.call("echo_groups", original), expected)
	resource.set("groupedPaths", original)
	original["楼🎮"][0] = alternate
	var stored: Variant = resource.get("groupedPaths")
	var detached := _same_groups(stored, expected)
	if detached:
		stored["楼🎮"][0] = alternate
		detached = _same_groups(resource.get("groupedPaths"), expected)

	var curve := Curve3D.new()
	var applied: bool = resource.call("apply_segment", curve, "楼🎮", 0) == true
	var baked := applied and curve.point_count == 3 and absf(curve.get_baked_length() - 10.0) < 0.25 \
		and curve.sample_baked(10).distance_to(path[2]) < 0.25
	var invalid := [
		{"row": [PackedVector2Array([Vector2.ONE])]},
		{"row": [PackedVector3Array([Vector3(INF, 0, 0)])]},
		{"row": [null]},
	]
	var over_count := []
	over_count.resize(257)
	over_count.fill(PackedVector3Array())
	invalid.append({"row": over_count})
	var refused := true
	for entry in invalid:
		resource.set("groupedPaths", entry)
		refused = refused and _same_groups(resource.get("groupedPaths"), expected)
	var missing: bool = resource.call("apply_segment", curve, "楼🎮", -1) == false \
		and resource.call("apply_segment", curve, "missing", 0) == false and curve.point_count == 3
	var cleared: bool = resource.call("apply_segment", curve, "楼🎮", 2) == true and curve.point_count == 0
	var text := _roundtrip(resource, expected, "tres")
	var binary := _roundtrip(resource, expected, "res")
	var curve_ref: WeakRef = weakref(curve)
	curve = null
	var resource_ref: WeakRef = weakref(resource)
	resource = null
	await process_frame
	var released := curve_ref.get_ref() == null and resource_ref.get_ref() == null
	var passed := defaults and metadata and methods and detached and baked and refused and missing \
		and cleared and text and binary and released
	print("GROUPED_3D_PATHS_SHARED defaults=", defaults, " metadata=", metadata, " methods=", methods,
		" detached=", detached, " baked=", baked, " refused=", refused, " missing=", missing,
		" cleared=", cleared, " text=", text, " binary=", binary, " released=", released)
	print("GROUPED_3D_PATHS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
