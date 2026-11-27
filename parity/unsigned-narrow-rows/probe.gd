extends SceneTree

const MIN_I64 := -9223372036854775807 - 1
const ROWS := [
	[&"byteRows", -128, 127, -64], [&"uByteRows", 0, 255, 128],
	[&"shortRows", -32768, 32767, -16384], [&"uShortRows", 0, 65535, 32768],
]

func _initialize() -> void:
	_probe.call_deferred()

func _matches(value: Variant, expected: Dictionary, nullable: bool) -> bool:
	return value is Dictionary and value == expected and value.get_typed_key_builtin() == TYPE_INT \
		and value.get_typed_value_builtin() == TYPE_ARRAY \
		and value.values().all(func(row): return row is Array and row.get_typed_builtin() == (TYPE_NIL if nullable else TYPE_INT))

func _round_trip(resource: Resource, field: StringName, expected: Dictionary, extension: String) -> bool:
	var path := "user://unsigned-narrow-rows-%d.%s" % [OS.get_process_id(), extension]
	if ResourceSaver.save(resource, path) != OK:
		return false
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var cleaned := DirAccess.remove_absolute(path) == OK
	return cleaned and loaded != null and loaded.get(field) == expected

func _probe() -> void:
	var script := load("res://scripts/kotlin_unsigned_narrow_rows.kt") as Script
	var resource := script.new() as Resource if script and script.can_instantiate() else null
	if resource == null:
		print("UNSIGNED_NARROW_ROWS_RESULT failures=1 cause=mount")
		quit(1)
		return
	var passed := true
	for spec: Array in ROWS:
		var field: StringName = spec[0]
		var low: int = spec[1]
		var high: int = spec[2]
		var middle: int = spec[3]
		var defaults := _matches(resource.get(field), {-1: [high], 0: []}, false)
		var template := {-1: [low, high], MIN_I64: [middle], 0: []}
		var input := template.duplicate(true)
		var answer: Variant = resource.call("echo_" + String(field), input)
		var exact := _matches(answer, template, false)
		resource.set(field, answer)
		input[-1][0] = 1
		var detached := _matches(answer, template, false) and _matches(resource.get(field), template, false)
		var lookup: bool = resource.call("lookup_" + String(field), -1) == [low, high] \
			and resource.call("lookup_" + String(field), MIN_I64) == [middle] and resource.call("lookup_" + String(field), 0) == [] \
			and resource.call("lookup_" + String(field), -2) == []
		var binary := _round_trip(resource, field, template, "res")
		var text := _round_trip(resource, field, template, "tres")
		print("UNSIGNED_NARROW_ROWS_SHARED kind=", field, " defaults=", defaults, " exact=", exact,
			" detached=", detached, " lookup=", lookup, " binary=", binary, " text=", text)
		passed = defaults and exact and detached and lookup and binary and text and passed
		if not "--shared-unsigned-narrow-reference" in OS.get_cmdline_user_args():
			passed = _check_kotlin(resource, field, template, answer, low, high) and passed
	print("UNSIGNED_NARROW_ROWS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)

func _check_kotlin(resource: Resource, field: StringName, template: Dictionary, shared_answer: Variant,
		low: int, high: int) -> bool:
	var name := String(field)
	var nullable_field := StringName("nullable" + name.left(1).to_upper() + name.substr(1))
	var nullable_default := _matches(resource.get(nullable_field), {-1: [high, null]}, true)
	var storage_detached := _matches(shared_answer, template, false)
	if storage_detached:
		shared_answer[-1][0] = 1
		storage_detached = _matches(resource.get(field), template, false)
	var nullable_template := {-1: [low, null, high], MIN_I64: [null], 0: []}
	var nullable_method := "echo_nullable_" + String(field)
	var answer: Variant = resource.call(nullable_method, nullable_template)
	resource.set(nullable_field, answer)
	var nullable := nullable_default and _matches(answer, nullable_template, true) \
		and _round_trip(resource, nullable_field, nullable_template, "res") \
		and _round_trip(resource, nullable_field, nullable_template, "tres")
	var refused := true
	var oversized: Array[int] = []
	oversized.resize(257)
	for shape in [[field, "echo_" + String(field), template, false], [nullable_field, nullable_method, nullable_template, true]]:
		var invalid := [{0: [0], -1: [true]}, {-1: [1.25]}, {-1: null}, {-1: oversized}, {"0": [0]}]
		invalid.append_array([{-1: [low - 1]}, {-1: [high + 1]}])
		if not shape[3]:
			invalid.append({-1: [null]})
		for wrong: Dictionary in invalid:
			refused = resource.callv(shape[1], [wrong]) == null and refused
			resource.set(shape[0], wrong)
			refused = _matches(resource.get(shape[0]), shape[2], shape[3]) and refused
	resource.set(field, {})
	resource.set(nullable_field, {})
	var cleared := _matches(resource.get(field), {}, false) and _matches(resource.get(nullable_field), {}, true)
	print("UNSIGNED_NARROW_ROWS_KOTLIN kind=", field, " nullable=", nullable, " refused=", refused,
		" cleared=", cleared, " storage_detached=", storage_detached)
	return nullable and refused and cleared and storage_detached
