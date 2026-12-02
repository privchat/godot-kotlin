extends SceneTree

const SOURCE := "res://scripts/kotlin_named_flat_packed_integrals.kt"
const NAME := &"資料🎮"
const KEEP := &"Anchor"
const CASE_VARIANT := &"anchor"


func _initialize() -> void:
	_probe.call_deferred()


func _samples() -> Array:
	return [
		[&"chunks", TYPE_PACKED_BYTE_ARRAY, PackedByteArray([0, 128, 255]),
			PackedByteArray(), PackedByteArray([255, 1]), 65536],
		[&"indices", TYPE_PACKED_INT32_ARRAY, PackedInt32Array([-2147483648, 2147483647]),
			PackedInt32Array(), PackedInt32Array([2147483647, -2147483648]), 16384],
		[&"identifiers", TYPE_PACKED_INT64_ARRAY,
			PackedInt64Array([-9223372036854775807 - 1, 9007199254740992, 9007199254740993, 9223372036854775807]),
			PackedInt64Array(), PackedInt64Array([9007199254740993, 9007199254740992]), 8192],
	]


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


func _roundtrip(resource: Resource, samples: Array, format: String, cleared: bool = false) -> bool:
	var path := "res://named-flat-packed-integrals-%s.%s" % [OS.get_process_id(), format]
	if ResourceSaver.save(resource, path) != OK:
		return false
	var restored := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var removed := DirAccess.remove_absolute(path) == OK
	if restored == null or not removed:
		return false
	for row in samples:
		var expected: Dictionary = {} if cleared else {NAME: row[4], CASE_VARIANT: row[2], KEEP: row[3]}
		if not _matches(restored.get(row[0]), row[1], expected):
			return false
	return true


func _rejects_invalid(resource: Resource, samples: Array) -> bool:
	var valid := true
	for row in samples:
		var property: StringName = row[0]
		var kind: int = row[1]
		var expected: Dictionary = {NAME: row[4], CASE_VARIANT: row[2], KEEP: row[3]}
		var too_many: Dictionary = {}
		for index in 257:
			too_many[StringName(str(index))] = row[3]
		var excess_value: Variant = row[3].duplicate()
		excess_value.resize(row[5])
		for invalid in [
			{"資料🎮": row[2]}, {NAME: row[2], &"wrong": [0]}, {NAME: row[2], &"packed": PackedFloat64Array()},
			{NAME: row[2], &"nil": null}, null,
			too_many, {StringName("🎮".repeat(257)): row[2]}, {&"big": excess_value, &"small": row[2]},
			Dictionary({}, TYPE_STRING, "", null, kind, "", null), _map(TYPE_ARRAY, {}),
		]:
			resource.set(property, invalid)
			valid = _matches(resource.get(property), kind, expected) and valid
		var limit_name := StringName("🎮".repeat(256))
		var at_limit := {limit_name: excess_value}
		var limit: Variant = resource.call("echo_" + str(property), at_limit)
		valid = _matches(limit, kind, at_limit) and valid
	return valid and resource.call("invalid_identifiers") == null


func _collect_wrappers() -> void:
	var helper := Node.new()
	var collector := "res://scripts/BuildProfileLifetime.cs"
	if ResourceLoader.exists(collector):
		helper.set_script(load(collector))
		for _frame in 3:
			helper.call("CollectWrappers")
			await process_frame
	helper.free()
	await process_frame


func _probe() -> void:
	var script := load(SOURCE) as Script
	var resource := script.new() as Resource if script and script.can_instantiate() else null
	if resource == null:
		print("NAMED_FLAT_PACKED_INTEGRALS_RESULT failures=1")
		quit(1)
		return
	var samples := _samples()
	var defaults := true
	var methods := true
	var detached := true
	var replaced := true
	for row in samples:
		var property: StringName = row[0]
		var kind: int = row[1]
		var expected := {NAME: row[2], KEEP: row[3], &"obsolete": row[2]}
		var input := _map(kind, expected)
		defaults = _matches(resource.get(property), kind, {}) and defaults
		methods = _matches(resource.call("echo_" + str(property), input), kind, expected) and methods
		resource.set(property, input)
		input[NAME] = row[3]
		var output: Dictionary = resource.get(property)
		output[NAME] = row[3]
		detached = _matches(resource.get(property), kind, expected) and detached
		var next := {NAME: row[4], CASE_VARIANT: row[2], KEEP: row[3]}
		resource.set(property, _map(kind, next))
		replaced = _matches(resource.get(property), kind, next) and replaced
	var state := GLTFState.new()
	var applied: bool = resource.call("apply_chunk", state, NAME) == true \
		and state.get_buffers() == [PackedByteArray([255, 1])]
	var missing: bool = resource.call("apply_chunk", state, &"missing") == false \
		and state.get_buffers() == [PackedByteArray([255, 1])]
	var text := _roundtrip(resource, samples, "tres")
	var binary := _roundtrip(resource, samples, "res")
	var strict := true
	if not OS.get_cmdline_user_args().has("--shared"):
		strict = _rejects_invalid(resource, samples)
		print("NAMED_FLAT_PACKED_INTEGRALS_KOTLIN malformed_atomic=", strict)
	var cleared: bool = resource.call("apply_chunk", state, KEEP) == true \
		and state.get_buffers() == [PackedByteArray()]
	for row in samples:
		resource.set(row[0], _map(row[1], {}))
		cleared = _matches(resource.get(row[0]), row[1], {}) and cleared
	cleared = _roundtrip(resource, samples, "res", true) and cleared
	var refs := [weakref(resource), weakref(state)]
	resource = null
	state = null
	await _collect_wrappers()
	var cleanup := refs.all(func(ref: WeakRef): return ref.get_ref() == null)
	var passed: bool = defaults and methods and detached and replaced and applied and missing \
		and text and binary and strict and cleared and cleanup
	print("NAMED_FLAT_PACKED_INTEGRALS_SHARED defaults=", defaults, " methods=", methods,
		" detached=", detached, " replaced=", replaced, " applied=", applied, " missing=", missing,
		" text=", text, " binary=", binary, " cleared=", cleared, " cleanup=", cleanup)
	print("NAMED_FLAT_PACKED_INTEGRALS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
