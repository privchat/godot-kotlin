extends SceneTree

const SOURCE := "res://scripts/kotlin_grouped_paths_3d.kt"

func _initialize() -> void:
	_probe.call_deferred()

func _matches(value: Variant, expected: Dictionary) -> bool:
	if not value is Dictionary or value.get_typed_key_builtin() != TYPE_STRING_NAME \
			or value.get_typed_value_builtin() != TYPE_ARRAY or value.size() != expected.size():
		return false
	for key in expected:
		var rows: Variant = value.get(key)
		if not rows is Array or rows.get_typed_builtin() != TYPE_PACKED_VECTOR3_ARRAY or rows != expected[key]:
			return false
	return true

func _round_trip(resource: Resource, expected: Dictionary, extension: String) -> bool:
	var path := "user://named-grouped-paths-%d.%s" % [OS.get_process_id(), extension]
	if ResourceSaver.save(resource, path) != OK:
		return false
	var restored := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var removed := DirAccess.remove_absolute(path) == OK
	return removed and restored != null and _matches(restored.get("namedPaths"), expected)

func _limits(resource: Resource, expected: Dictionary) -> bool:
	var capacity := PackedVector3Array()
	capacity.resize(4096)
	var full: Array[PackedVector3Array] = [capacity]
	var maximum: Dictionary[StringName, Array] = {StringName("路".repeat(256)): full}
	var limit := _matches(resource.call("echo_named", maximum), maximum)
	var excessive_rows := []
	excessive_rows.resize(257)
	excessive_rows.fill(PackedVector3Array())
	var invalid := [
		{"plain_string": full},
		{&"different_row": [PackedVector2Array([Vector2.ZERO])]},
		{&"nonfinite": [PackedVector3Array([Vector3(INF, 0, 0)])]},
		{StringName("路".repeat(257)): full},
		{&"too_many_rows": excessive_rows},
		{&"too_many_values": [capacity, PackedVector3Array([Vector3.ZERO])]},
	]
	var rejected := true
	for value: Dictionary in invalid:
		rejected = resource.callv("echo_named", [value]) == null and rejected
		resource.set("namedPaths", value)
		rejected = rejected and _matches(resource.get("namedPaths"), expected)
	var returned: bool = resource.call("invalid_named_key") == null and resource.call("invalid_named_point") == null
	var reverted := _matches(resource.property_get_revert("namedPaths"), {})
	resource.set("namedPaths", {})
	var emptied := _matches(resource.get("namedPaths"), {})
	print("NAMED_GROUPED_3D_KOTLIN limit=", limit, " refused=", rejected, " return_refused=", returned,
		" revert=", reverted, " emptied=", emptied)
	return limit and rejected and returned and reverted and emptied

func _probe() -> void:
	var script := load(SOURCE) as Script
	var resource := script.new() as Resource if script and script.can_instantiate() else null
	if resource == null or not resource.has_method("echo_named"):
		print("NAMED_GROUPED_3D_RESULT failures=1")
		quit(1)
		return
	var path := PackedVector3Array([Vector3.ZERO, Vector3(3, 4, 0), Vector3(3, 4, 5)])
	var rows: Array[PackedVector3Array] = [path, PackedVector3Array()]
	var empty: Array[PackedVector3Array] = []
	var expected: Dictionary[StringName, Array] = {&"路径🚀": rows, &"Empty": empty, &"empty": rows}
	var defaults := _matches(resource.get("namedPaths"), {})
	var metadata := resource.get_property_list().any(func(info: Dictionary) -> bool:
		return info.name == &"namedPaths" and info.type == TYPE_DICTIONARY \
			and (info.usage & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) \
			== (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR))
	var input := expected.duplicate(true)
	var echoed: Variant = resource.call("echo_named", input)
	var methods := _matches(echoed, expected)
	resource.set("namedPaths", input)
	input[&"路径🚀"][0] = PackedVector3Array()
	var copied: Variant = resource.get("namedPaths")
	var detached := _matches(copied, expected) and _matches(echoed, expected)
	if detached:
		copied[&"路径🚀"][0] = PackedVector3Array()
		detached = _matches(resource.get("namedPaths"), expected)
	var curve := Curve3D.new()
	var applied: bool = resource.call("apply_named", curve, &"路径🚀", 0) == true
	var baked := applied and curve.point_count == 3 and absf(curve.get_baked_length() - 10.0) < 0.25 \
		and curve.sample_baked(10).distance_to(path[2]) < 0.25
	var missing: bool = resource.call("apply_named", curve, &"missing", 0) == false and curve.point_count == 3
	var cleared: bool = resource.call("apply_named", curve, &"路径🚀", 1) == true and curve.point_count == 0
	var text := _round_trip(resource, expected, "tres")
	var binary := _round_trip(resource, expected, "res")
	var limits := true if "--shared" in OS.get_cmdline_user_args() else _limits(resource, expected)
	var curve_ref: WeakRef = weakref(curve)
	var resource_ref: WeakRef = weakref(resource)
	curve = null
	resource = null
	if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
		var gc := Node.new()
		gc.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _frame in range(3):
			gc.call("CollectWrappers")
			await process_frame
		gc.free()
	await process_frame
	var released := curve_ref.get_ref() == null and resource_ref.get_ref() == null
	print("NAMED_GROUPED_3D_SHARED defaults=", defaults, " metadata=", metadata, " methods=", methods,
		" detached=", detached, " baked=", baked, " missing=", missing, " cleared=", cleared,
		" text=", text, " binary=", binary, " released=", released)
	var passed := defaults and metadata and methods and detached and baked and missing and cleared and text and binary and released and limits
	print("NAMED_GROUPED_3D_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
