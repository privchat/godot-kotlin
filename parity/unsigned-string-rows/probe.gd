extends SceneTree

const MID := -9223372036854775807 - 1
const LOCALIZED := "猫の名前 🐉"
const ESCAPED := "line one\nquote \" and \\ and tab\t"

func _initialize() -> void:
	_probe.call_deferred()

func _matches(value: Variant, expected: Dictionary, nullable: bool) -> bool:
	return value is Dictionary and value == expected and value.get_typed_key_builtin() == TYPE_INT \
		and value.get_typed_value_builtin() == TYPE_ARRAY \
		and value.values().all(func(row): return row is Array and row.get_typed_builtin() == (TYPE_NIL if nullable else TYPE_STRING))

func _round_trip(resource: Resource, field: StringName, expected: Dictionary, extension: String) -> bool:
	var path := "user://unsigned-string-rows-%d.%s" % [OS.get_process_id(), extension]
	if ResourceSaver.save(resource, path) != OK:
		return false
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var cleaned := DirAccess.remove_absolute(path) == OK
	return cleaned and loaded != null and loaded.get(field) == expected

func _probe() -> void:
	var script := load("res://scripts/kotlin_unsigned_string_rows.kt") as Script
	var resource := script.new() as Resource if script and script.can_instantiate() else null
	if resource == null:
		print("UNSIGNED_STRING_ROWS_RESULT failures=1 cause=mount")
		quit(1)
		return
	var defaults := _matches(resource.get(&"text"), {0: []}, false)
	var input := {-1: [LOCALIZED, ESCAPED, ""], MID: ["é"], -2: ["é"], 0: []}
	var expected := input.duplicate(true)
	var answer: Variant = resource.call(&"echo_text", input)
	var exact := _matches(answer, expected, false)
	resource.set(&"text", answer)
	input[-1][0] = "changed"
	var detached := _matches(answer, expected, false) and _matches(resource.get(&"text"), expected, false)
	var lookup: bool = resource.call(&"lookup_text", -1) == [LOCALIZED, ESCAPED, ""] \
		and resource.call(&"lookup_text", MID) == ["é"] \
		and resource.call(&"lookup_text", -2) == ["é"] and resource.call(&"lookup_text", 0) == []
	var binary := _round_trip(resource, &"text", expected, "res")
	var text := _round_trip(resource, &"text", expected, "tres")
	var shared := defaults and exact and detached and lookup and binary and text
	print("UNSIGNED_STRING_ROWS_SHARED defaults=", defaults, " exact=", exact, " detached=", detached,
		" lookup=", lookup, " binary=", binary, " text=", text)
	var passed := shared
	if not "--shared-unsigned-string-reference" in OS.get_cmdline_user_args():
		passed = _check_kotlin(resource, expected, answer) and shared
	print("UNSIGNED_STRING_ROWS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)

func _check_kotlin(resource: Resource, expected: Dictionary, shared_answer: Variant) -> bool:
	var storage_detached := _matches(shared_answer, expected, false)
	if storage_detached:
		shared_answer[-1][0] = "changed"
		storage_detached = _matches(resource.get(&"text"), expected, false)
	var nullable_value := {-1: [LOCALIZED, null, ESCAPED], MID: [null], 0: []}
	var answer: Variant = resource.call(&"echo_nullable_text", nullable_value)
	resource.set(&"nullableText", answer)
	var nullable := _matches(answer, nullable_value, true) \
		and _round_trip(resource, &"nullableText", nullable_value, "res") \
		and _round_trip(resource, &"nullableText", nullable_value, "tres")
	var refused := true
	var oversized: Array[String] = []
	oversized.resize(257)
	for shape in [[&"text", &"echo_text", expected, false],
			[&"nullableText", &"echo_nullable_text", nullable_value, true]]:
		var invalid := [{0: ["valid"], -1: [1]}, {-1: [&"string_name_is_not_a_string"]}, {-1: null}, {-1: oversized}, {"0": ["x"]}, {-1: [true]}]
		if not shape[3]:
			invalid.append({-1: [null]})
		for wrong: Dictionary in invalid:
			refused = resource.callv(shape[1], [wrong]) == null and refused
			resource.set(shape[0], wrong)
			refused = _matches(resource.get(shape[0]), shape[2], shape[3]) and refused
	resource.set(&"text", {})
	resource.set(&"nullableText", {})
	var cleared := _matches(resource.get(&"text"), {}, false) and _matches(resource.get(&"nullableText"), {}, true)
	print("UNSIGNED_STRING_ROWS_KOTLIN nullable=", nullable, " refused=", refused, " cleared=", cleared, " storage_detached=", storage_detached)
	return nullable and refused and cleared and storage_detached
