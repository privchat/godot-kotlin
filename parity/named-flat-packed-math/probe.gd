extends SceneTree

const SOURCE := "res://scripts/kotlin_named_flat_packed_math.kt"


func _initialize() -> void:
	_probe.call_deferred()


func _samples() -> Dictionary:
	return {
		&"outlines": [TYPE_PACKED_VECTOR2_ARRAY, PackedVector2Array([Vector2(1, 2), Vector2(-3, 4)]), PackedVector2Array()],
		&"routes": [TYPE_PACKED_VECTOR3_ARRAY, PackedVector3Array([Vector3(0, 0, 0), Vector3(1, 2, 3)]), PackedVector3Array()],
		&"tangents": [TYPE_PACKED_VECTOR4_ARRAY, PackedVector4Array([Vector4(1, 0, 0, -1)]), PackedVector4Array()],
		&"palettes": [TYPE_PACKED_COLOR_ARRAY, PackedColorArray([Color(2.0, 0.25, 0.5, 0.125), Color(0.25, 4.0, 0.5, 1.0)]), PackedColorArray()],
	}


func _map(kind: int, data: Dictionary) -> Dictionary:
	return Dictionary(data, TYPE_STRING_NAME, "", null, kind, "", null)


func _matches(value: Variant, kind: int, expected: Dictionary) -> bool:
	if not value is Dictionary or value.get_typed_key_builtin() != TYPE_STRING_NAME \
			or value.get_typed_value_builtin() != kind or value.size() != expected.size():
		return false
	for key in value:
		if typeof(key) != TYPE_STRING_NAME or not expected.has(key) or value[key] != expected[key]:
			return false
	return true


func _roundtrip(resource: Resource, samples: Dictionary, format: String) -> bool:
	var path := "user://named-flat-packed-math-%s.%s" % [OS.get_process_id(), format]
	if ResourceSaver.save(resource, path) != OK:
		return false
	var restored := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var valid := restored != null and DirAccess.remove_absolute(path) == OK
	for property in samples:
		var sample: Array = samples[property]
		valid = valid and _matches(restored.get(property), sample[0], {&"路🎮": sample[1], &"ROUTE": sample[2]})
	return valid


func _refuses_invalid(resource: Resource, samples: Dictionary) -> bool:
	for property in samples:
		var sample: Array = samples[property]
		var too_many: Dictionary = {}
		for index in 257:
			too_many[StringName(str(index))] = sample[2]
		var wrong := PackedByteArray([12])
		for invalid in [
			{"路🎮": sample[1]}, {&"ok": sample[1], &"wrong": wrong},
			{&"ok": sample[1], &"nil": null}, too_many,
			{StringName("a".repeat(257)): sample[1]},
		]:
			resource.set(property, invalid)
			if not _matches(resource.get(property), sample[0], {&"路🎮": sample[1], &"ROUTE": sample[2]}):
				return false
	var overfilled := PackedVector3Array()
	overfilled.resize(4097)
	for invalid_path in [overfilled, PackedVector3Array([Vector3(INF, 0, 0)])]:
		resource.set(&"routes", {&"bad": invalid_path})
		var route_sample: Array = samples[&"routes"]
		if not _matches(resource.get(&"routes"), TYPE_PACKED_VECTOR3_ARRAY, {&"路🎮": route_sample[1], &"ROUTE": route_sample[2]}):
			return false
	return true


func _collect_wrappers() -> void:
	var collector := "res://scripts/BuildProfileLifetime.cs"
	if ResourceLoader.exists(collector):
		var helper := Node.new()
		helper.set_script(load(collector))
		for _frame in range(3):
			helper.call("CollectWrappers")
			await process_frame
		helper.free()
	await process_frame


func _probe() -> void:
	var script := load(SOURCE) as Script
	var resource := script.new() as Resource if script and script.can_instantiate() else null
	if resource == null:
		print("NAMED_FLAT_PACKED_MATH_RESULT failures=1")
		quit(1)
		return
	var samples := _samples()
	var defaults := true
	var methods := true
	var detached := true
	for property in samples:
		var sample: Array = samples[property]
		var expected := {&"路🎮": sample[1], &"ROUTE": sample[2]}
		var input := _map(sample[0], expected)
		defaults = defaults and _matches(resource.get(property), sample[0], {})
		methods = methods and _matches(resource.call("echo_" + str(property), input), sample[0], expected)
		resource.set(property, input)
		input[&"路🎮"] = sample[2]
		var output: Dictionary = resource.get(property)
		output[&"路🎮"] = sample[2]
		detached = detached and _matches(resource.get(property), sample[0], expected)
	var curve := Curve3D.new()
	var gradient := Gradient.new()
	var applied: bool = resource.call("apply_route", curve, &"路🎮") == true \
		and curve.point_count == 2 and curve.get_point_position(1) == Vector3(1, 2, 3) \
		and resource.call("apply_palette", gradient, &"路🎮") == true \
		and gradient.sample(0) == Color(2.0, 0.25, 0.5, 0.125)
	var refused: bool = resource.call("apply_route", curve, &"missing") == false and curve.point_count == 2 \
		and resource.call("apply_palette", gradient, &"ROUTE") == false
	var text := _roundtrip(resource, samples, "tres")
	var binary := _roundtrip(resource, samples, "res")
	var strict := true
	if not OS.get_cmdline_user_args().has("--shared"):
		strict = _refuses_invalid(resource, samples)
		print("NAMED_FLAT_PACKED_MATH_KOTLIN malformed_atomic=", strict)
	var cleared: bool = resource.call("apply_route", curve, &"ROUTE") == true and curve.point_count == 0
	for property in samples:
		var sample: Array = samples[property]
		resource.set(property, _map(sample[0], {}))
		cleared = cleared and _matches(resource.get(property), sample[0], {})
	var refs := [weakref(resource), weakref(curve), weakref(gradient)]
	resource = null
	curve = null
	gradient = null
	await _collect_wrappers()
	var cleanup := refs.all(func(ref: WeakRef): return ref.get_ref() == null)
	var passed: bool = defaults and methods and detached and applied and refused and text and binary and strict and cleared and cleanup
	print("NAMED_FLAT_PACKED_MATH_SHARED defaults=", defaults, " methods=", methods,
		" detached=", detached, " applied=", applied, " refused=", refused, " text=", text,
		" binary=", binary, " cleared=", cleared, " cleanup=", cleanup)
	print("NAMED_FLAT_PACKED_MATH_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
