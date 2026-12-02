extends SceneTree

const SOURCE := "res://scripts/kotlin_named_flat_packed_floats.kt"
const NAME := &"外形🎮"
const BROKEN := &"reversed"
const EMPTY := &"empty"
const WEIGHTS := &"blendWeights"
const MINIMA := &"minima"
const MAXIMA := &"maxima"


func _initialize() -> void:
	_probe.call_deferred()


func _samples() -> Dictionary:
	return {
		WEIGHTS: [TYPE_PACKED_FLOAT32_ARRAY, PackedFloat32Array([0.125, 1.0]),
			PackedFloat32Array([0.75, -0.25]), PackedFloat32Array([0.5]), PackedFloat32Array(), 16384],
		MINIMA: [TYPE_PACKED_FLOAT64_ARRAY, PackedFloat64Array([0.0, -1.0]),
			PackedFloat64Array([0.5, -2.0]), PackedFloat64Array([9.0, 9.0]), PackedFloat64Array(), 8192],
		MAXIMA: [TYPE_PACKED_FLOAT64_ARRAY, PackedFloat64Array([1.0, 1.0]),
			PackedFloat64Array([2.0, 4.0]), PackedFloat64Array([1.0, 1.0]), PackedFloat64Array(), 8192],
	}


func _map(kind: int, data: Dictionary) -> Dictionary:
	return Dictionary(data, TYPE_STRING_NAME, "", null, kind, "", null)


func _matches(value: Variant, kind: int, expected: Dictionary) -> bool:
	if not value is Dictionary or value.get_typed_key_builtin() != TYPE_STRING_NAME \
			or value.get_typed_value_builtin() != kind or value.size() != expected.size():
		return false
	for key in value:
		if typeof(key) != TYPE_STRING_NAME or not expected.has(key) or typeof(value[key]) != kind \
				or value[key] != expected[key]:
			return false
	return true


func _roundtrip(resource: Resource, samples: Dictionary, expected: Dictionary, format: String) -> bool:
	var path := "res://named-flat-packed-floats-%s.%s" % [OS.get_process_id(), format]
	if ResourceSaver.save(resource, path) != OK:
		return false
	var restored := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var removed := DirAccess.remove_absolute(path) == OK
	if restored == null or not removed:
		return false
	for property in samples:
		if not _matches(restored.get(property), samples[property][0], expected[property]):
			return false
	return true


func _rejects_invalid(resource: Resource, samples: Dictionary, expected: Dictionary) -> bool:
	var valid := true
	for property in samples:
		var row: Array = samples[property]
		var kind: int = row[0]
		var too_many: Dictionary = {}
		for index in 257:
			too_many[StringName(str(index))] = row[4]
		var limit: Variant = row[4].duplicate()
		limit.resize(row[5])
		var nonfinite: Variant = PackedFloat32Array([NAN, INF, -INF]) if kind == TYPE_PACKED_FLOAT32_ARRAY \
			else PackedFloat64Array([NAN, INF, -INF])
		var other_width: Variant = PackedFloat64Array([0.5]) if kind == TYPE_PACKED_FLOAT32_ARRAY \
			else PackedFloat32Array([0.5])
		for invalid in [
			null, {"外形🎮": row[2]}, {NAME: row[2], &"nil": null}, {NAME: row[2], &"bad": other_width},
			{NAME: row[2], &"bad": [0.5]}, {NAME: row[2], &"nonfinite": nonfinite}, too_many,
			{StringName("🎮".repeat(257)): row[2]}, {&"big": limit, &"small": row[2]},
			Dictionary({}, TYPE_STRING, "", null, kind, "", null), _map(TYPE_ARRAY, {}),
		]:
			resource.set(property, invalid)
			valid = _matches(resource.get(property), kind, expected[property]) and valid
		var at_limit := {StringName("🎮".repeat(256)): limit}
		var output: Variant = resource.call("echo_" + str(property), at_limit)
		valid = _matches(output, kind, at_limit) and valid
	return valid and resource.call("invalid_floats") == null and resource.call("invalid_doubles") == null


func _engine_matches(mesh: GLTFMesh, accessor: GLTFAccessor, expected: Dictionary) -> bool:
	return mesh.get_blend_weights() == expected[WEIGHTS][NAME] \
		and accessor.get_min() == expected[MINIMA][NAME] and accessor.get_max() == expected[MAXIMA][NAME]


func _collect_wrappers() -> void:
	var path := "res://scripts/BuildProfileLifetime.cs"
	if ResourceLoader.exists(path):
		var helper := Node.new()
		helper.set_script(load(path))
		for _frame in 3:
			helper.call("CollectWrappers")
			await process_frame
		helper.free()
	await process_frame


func _probe() -> void:
	var script := load(SOURCE) as Script
	var resource := script.new() as Resource if script and script.can_instantiate() else null
	if resource == null:
		print("NAMED_FLAT_PACKED_FLOATS_RESULT failures=1")
		quit(1)
		return
	var samples := _samples()
	var defaults := true
	var methods := true
	var detached := true
	var replaced := true
	var expected := {}
	for property in samples:
		var row: Array = samples[property]
		var kind: int = row[0]
		var initial := {NAME: row[1], &"obsolete": row[1]}
		var input := _map(kind, initial)
		defaults = _matches(resource.get(property), kind, {}) and defaults
		methods = _matches(resource.call("echo_" + str(property), input), kind, initial) and methods
		resource.set(property, input)
		input[NAME] = row[4]
		var output: Dictionary = resource.get(property)
		output[NAME] = row[4]
		detached = _matches(resource.get(property), kind, initial) and detached
		expected[property] = {NAME: row[2], BROKEN: row[3], EMPTY: row[4]}
		resource.set(property, _map(kind, expected[property]))
		replaced = _matches(resource.get(property), kind, expected[property]) and replaced

	var mesh := GLTFMesh.new()
	var accessor := GLTFAccessor.new()
	accessor.set_accessor_type(GLTFAccessor.TYPE_VEC2)
	var applied: bool = resource.call("apply_profile", mesh, accessor, NAME) == true \
		and _engine_matches(mesh, accessor, expected)
	var refused: bool = resource.call("apply_profile", mesh, accessor, &"missing") == false \
		and resource.call("apply_profile", mesh, accessor, BROKEN) == false \
		and resource.call("apply_profile", mesh, accessor, EMPTY) == false \
		and _engine_matches(mesh, accessor, expected)
	var text := _roundtrip(resource, samples, expected, "tres")

	expected[MINIMA][NAME] = PackedFloat64Array([1.0000000000000002, -2.0000000000000004])
	expected[MAXIMA][NAME] = PackedFloat64Array([1.0000000000000004, 4.0])
	resource.set(MINIMA, _map(TYPE_PACKED_FLOAT64_ARRAY, expected[MINIMA]))
	resource.set(MAXIMA, _map(TYPE_PACKED_FLOAT64_ARRAY, expected[MAXIMA]))
	var precise: bool = expected[MINIMA][NAME][0] != 1.0 \
		and expected[MINIMA][NAME][0] != expected[MAXIMA][NAME][0] \
		and resource.call("apply_profile", mesh, accessor, NAME) == true \
		and _engine_matches(mesh, accessor, expected) and _roundtrip(resource, samples, expected, "res")

	var strict := true
	if not OS.get_cmdline_user_args().has("--shared"):
		strict = _rejects_invalid(resource, samples, expected)
		print("NAMED_FLAT_PACKED_FLOATS_KOTLIN malformed_atomic=", strict)
	var cleared := true
	for property in samples:
		expected[property] = {}
		resource.set(property, _map(samples[property][0], {}))
		cleared = _matches(resource.get(property), samples[property][0], {}) and cleared
	cleared = _roundtrip(resource, samples, expected, "res") and cleared

	var refs := [weakref(resource), weakref(mesh), weakref(accessor)]
	resource = null
	mesh = null
	accessor = null
	await _collect_wrappers()
	var cleanup := refs.all(func(ref: WeakRef): return ref.get_ref() == null)
	var passed: bool = defaults and methods and detached and replaced and applied and refused \
		and text and precise and strict and cleared and cleanup
	print("NAMED_FLAT_PACKED_FLOATS_SHARED defaults=", defaults, " methods=", methods,
		" detached=", detached, " replaced=", replaced, " applied=", applied, " refused=", refused,
		" text=", text, " precise_binary=", precise, " cleared=", cleared, " cleanup=", cleanup)
	print("NAMED_FLAT_PACKED_FLOATS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
