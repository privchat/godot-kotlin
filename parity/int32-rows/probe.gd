extends SceneTree

const MID := -9223372036854775807 - 1
const DEFAULT_ROWS := [[-2147483648, 2147483647], []]

func _initialize() -> void:
	_probe.call_deferred()

func _matches(value: Variant, expected: Array, nullable: bool) -> bool:
	if not value is Array or value != expected or value.get_typed_builtin() != TYPE_ARRAY:
		return false
	return value.all(func(row): return row is Array and row.get_typed_builtin() == (TYPE_NIL if nullable else TYPE_INT))

func _round_trip(resource: Resource, field: StringName, expected: Array, nullable: bool, extension: String, check_types: bool = true) -> bool:
	var path := "user://int32-rows-%d.%s" % [OS.get_process_id(), extension]
	if ResourceSaver.save(resource, path) != OK:
		return false
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var removed := DirAccess.remove_absolute(path) == OK
	if not removed or loaded == null:
		return false
	var persisted: Variant = loaded.get(field)
	return _matches(persisted, expected, nullable) if check_types else persisted == expected

func _probe() -> void:
	var script := load("res://scripts/kotlin_int32_rows.kt") as Script
	var resource := script.new() as Resource if script and script.can_instantiate() else null
	if resource == null:
		print("INT32_ROWS_RESULT failures=1 cause=mount")
		quit(1)
		return
	var csharp := "--shared-int32-reference" in OS.get_cmdline_user_args()
	var input: Array[int] = [-2147483648, -1, 0, 1, 2147483647]
	var empty: Array[int] = []
	var expected := [input.duplicate(), []]
	var echoed: Variant = resource.call(&"echo_rows", [input, empty])
	var exact := _matches(echoed, expected, false)
	resource.set(&"rows", echoed)
	input[0] = 1
	var detached := _matches(echoed, expected, false) and _matches(resource.get(&"rows"), expected, false)
	if not csharp and exact:
		echoed[0][1] = 7
		detached = detached and _matches(resource.get(&"rows"), expected, false)
	# The official .res writer reloads C#'s nested INT array cells without their type tag.
	var binary := _round_trip(resource, &"rows", expected, false, "res", not csharp)
	var text := _round_trip(resource, &"rows", expected, false, "tres")
	var unsigned := _check_unsigned(resource, csharp)
	print("INT32_ROWS_SHARED exact=", exact, " detached=", detached, " binary=", binary, " text=", text, " unsigned=", unsigned)
	var narrow := _check_narrow_widths(resource, csharp)
	print("NARROW_INTEGER_ROWS shapes=", narrow, " expected=10")
	var passed := exact and detached and binary and text and unsigned and narrow == 10
	var flat := _check_flat_integer_keys(resource, csharp)
	print("FLAT_INTEGER_KEYS shapes=", flat, " expected=14")
	passed = flat == 14 and passed
	var all_pairs := _check_flat_pairs(resource, csharp)
	print("FLAT_INTEGER_PAIRS shapes=", all_pairs, " expected=105")
	passed = all_pairs == 105 and passed
	if not csharp:
		passed = _check_kotlin(resource, expected) and passed
	print("INT32_ROWS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)

func _check_kotlin(resource: Resource, expected: Array) -> bool:
	var expected_nulls := [[-2147483648, null, 2147483647], []]
	var defaults := _matches(resource.property_get_revert(&"rows"), DEFAULT_ROWS, false)
	defaults = defaults and _matches(resource.property_get_revert(&"nullableRows"), expected_nulls, true)
	var echo: Variant = resource.call(&"echo_nullable_rows", expected_nulls)
	var nullable := _matches(echo, expected_nulls, true)
	resource.set(&"nullableRows", echo)
	nullable = nullable and _round_trip(resource, &"nullableRows", expected_nulls, true, "res")
	var refused := true
	var oversized_row: Array[int] = []
	oversized_row.resize(257)
	var oversized_outer: Array[Array] = []
	oversized_outer.resize(257)
	oversized_outer.fill([])
	for fixture in [
		[&"rows", &"echo_rows", expected, false],
		[&"nullableRows", &"echo_nullable_rows", expected_nulls, true],
	]:
		var field: StringName = fixture[0]
		var method: StringName = fixture[1]
		var accepted: Array = fixture[2]
		var allows_null: bool = fixture[3]
		var invalid := [[[0], [2147483648]], [[0], [-2147483649]], [[0], [1.0]], [[0], ["1"]],
			[[0], oversized_row], oversized_outer]
		if not allows_null:
			invalid.append([[0], [null]])
		for shape: Array in invalid:
			refused = resource.callv(method, [shape]) == null and refused
			resource.set(field, shape)
			refused = _matches(resource.get(field), accepted, allows_null) and refused
	var oversized_return: bool = resource.call(&"oversized_return") == null
	var max_row: Array[int] = []
	max_row.resize(256)
	var max_matrix: Array[Array] = []
	max_matrix.resize(256)
	max_matrix.fill(max_row)
	var bounded: Variant = resource.call(&"echo_rows", max_matrix)
	var limit_ok := _matches(bounded, max_matrix, false)
	resource.set(&"rows", [])
	resource.set(&"nullableRows", [])
	var cleared := _matches(resource.get(&"rows"), [], false) and _matches(resource.get(&"nullableRows"), [], true)
	print("INT32_ROWS_KOTLIN nullable=", nullable, " defaults=", defaults, " refused=", refused,
		" bound=", limit_ok, " refused_return=", oversized_return, " cleared=", cleared)
	return nullable and defaults and refused and limit_ok and oversized_return and cleared

func _matches_unsigned(value: Variant, expected: Dictionary, nullable: bool) -> bool:
	return value is Dictionary and value == expected and value.get_typed_key_builtin() == TYPE_INT \
		and value.get_typed_value_builtin() == TYPE_ARRAY \
		and value.values().all(func(row): return row is Array and row.get_typed_builtin() == (TYPE_NIL if nullable else TYPE_INT))

func _check_unsigned(resource: Resource, csharp: bool) -> bool:
	var default_value: Variant = resource.get(&"unsignedRows")
	if not _matches_unsigned(default_value, {-1: [-2147483648, 2147483647]}, false):
		return false
	var input := {-1: [-2147483648, 2147483647], MID: [-1], 0: []}
	var expected := input.duplicate(true)
	var answer: Variant = resource.call(&"echo_unsigned_rows", input)
	if not _matches_unsigned(answer, expected, false):
		return false
	input[-1][0] = 0
	resource.set(&"unsignedRows", answer)
	var lookup: bool = answer == expected and resource.call(&"unsigned_lookup", -1) == expected[-1] \
		and resource.call(&"unsigned_lookup", MID) == [-1] and resource.call(&"unsigned_lookup", 0) == []
	var stored := true
	for extension: String in ["res", "tres"]:
		stored = _round_trip_unsigned(resource, &"unsignedRows", expected, extension) and stored
	if csharp:
		return lookup and stored
	var nullable := {-1: [-2147483648, null], MID: [2147483647], 0: []}
	var nullable_answer: Variant = resource.call(&"echo_unsigned_nullable_rows", nullable)
	resource.set(&"unsignedNullableRows", nullable_answer)
	var allowed := _matches_unsigned(nullable_answer, nullable, true) \
		and _round_trip_unsigned(resource, &"unsignedNullableRows", nullable, "res")
	var refused := true
	var oversized: Array[int] = []
	oversized.resize(257)
	for shape in [[&"unsignedRows", &"echo_unsigned_rows", expected, false],
			[&"unsignedNullableRows", &"echo_unsigned_nullable_rows", nullable, true]]:
		var invalid := [{0: [], -1: [2147483648]}, {-1: [-2147483649]}, {-1: [1.0]}, {-1: ["1"]},
			{-1: oversized}, {"0": [0]}]
		if not shape[3]:
			invalid.append({-1: [null]})
		for wrong: Dictionary in invalid:
			refused = resource.callv(shape[1], [wrong]) == null and refused
			resource.set(shape[0], wrong)
			refused = _matches_unsigned(resource.get(shape[0]), shape[2], shape[3]) and refused
	return lookup and stored and allowed and refused

func _round_trip_unsigned(resource: Resource, field: StringName, expected: Dictionary, extension: String) -> bool:
	var path := "user://unsigned-int32-rows-%d.%s" % [OS.get_process_id(), extension]
	if ResourceSaver.save(resource, path) != OK:
		return false
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var cleaned := DirAccess.remove_absolute(path) == OK
	return cleaned and loaded != null and loaded.get(field) == expected

func _check_narrow_widths(resource: Resource, shared_only: bool) -> int:
	var passed := 0
	for width in [["Byte", -128, 127], ["UByte", 0, 255], ["Short", -32768, 32767],
		["UShort", 0, 65535], ["UInt", 0, 4294967295]]:
		for nullable in [false, true]:
			var field: String = ("nullable" if nullable else "strict") + width[0]
			var method := "echo_" + field
			var strict: Array[int] = [width[1], width[2]]
			var row: Array = [width[1], null, width[2]] if nullable else strict
			var empty: Array = [] if nullable else ([] as Array[int])
			var expected: Array[Array] = [row, empty]
			var answer: Variant = resource.call(method, expected)
			if not _matches(answer, expected, nullable):
				print("NARROW_ROW_MISMATCH ", field, " echo=", answer)
				continue
			resource.set(field, answer)
			if not _round_trip(resource, field, expected, nullable, "res", false):
				print("NARROW_ROW_MISMATCH ", field, " storage")
				continue
			var accepted := true
			if not shared_only:
				var wrong: Array = [width[1] - 1, width[2] + 1, 1.0, "1"]
				if not nullable:
					wrong.append(null)
				for invalid in wrong:
					var partial := [[0], [invalid]]
					accepted = resource.callv(method, [partial]) == null and accepted
					resource.set(field, partial)
					accepted = _matches(resource.get(field), expected, nullable) and accepted
			var cleared: Array[Array] = []
			resource.set(field, cleared)
			if accepted and _matches(resource.get(field), [], nullable):
				passed += 1
	return passed

func _check_flat_integer_keys(resource: Resource, shared_only: bool) -> int:
	var passed := 0
	for width in [["Byte", -128, 127, -128], ["UByte", 0, 255, 255],
		["Short", -32768, 32767, -32768], ["UShort", 0, 65535, 65535],
		["Int", -2147483648, 2147483647, -2147483648], ["UInt", 0, 4294967295, 4294967295],
		["ULong", MID, -1, -1]]:
		for nullable in [false, true]:
			var field: String = ("optional" if nullable else "required") + width[0] + "Keys"
			var method := "echo_" + field
			var strict: Dictionary[int, int] = {width[1]: MID, width[2]: 9223372036854775807}
			var mixed: Dictionary[int, Variant] = {width[1]: null, width[2]: 9223372036854775807}
			var expected: Dictionary = mixed if nullable else strict
			var initial: Variant = resource.get(field)
			if not initial is Dictionary or initial != {width[3]: null if nullable else -1}:
				print("FLAT_KEY_MISMATCH ", field, " initial=",initial)
				continue
			var echo: Variant = resource.callv(method, [expected])
			if not echo is Dictionary or echo != expected or echo.get_typed_key_builtin() != TYPE_INT or echo.get_typed_value_builtin() != (TYPE_NIL if nullable else TYPE_INT):
				print("FLAT_KEY_MISMATCH ", field, " echo=",echo)
				continue
			resource.set(field, echo)
			var good := _round_trip_unsigned(resource, field, expected, "res")
			if not shared_only:
				var wrong: Array = [{"1": 7}, {0: 1.5}]
				if width[0] != "ULong":
					wrong.append({0: 1, width[1] - 1: 2})
					wrong.append({0: 1, width[2] + 1: 2})
				if not nullable:
					wrong.append({0: null})
				for invalid in wrong:
					good = resource.callv(method, [invalid]) == null and good
					resource.set(field, invalid)
					good = resource.get(field) == expected and good
			var cleared := expected.duplicate()
			cleared.clear()
			resource.set(field, cleared)
			if good and resource.get(field) == {}:
				passed += 1
	return passed

const INTEGER_WIDTHS := {
	"Byte": [-128, 127, "int8"], "UByte": [0, 255, "uint8"],
	"Short": [-32768, 32767, "int16"], "UShort": [0, 65535, "uint16"],
	"Int": [-2147483648, 2147483647, "int32"], "UInt": [0, 4294967295, "uint32"],
	"ULong": [MID, -1, "uint64"],
}

func _check_flat_pairs(resource: Resource, shared_only: bool) -> int:
	var kotlin: bool = resource.get_script().resource_path.ends_with(".kt")
	var properties := {}
	for info in resource.get_property_list():
		properties[String(info.name)] = info
	var saved := {}
	for key: String in INTEGER_WIDTHS.keys() + ["Long"]:
		for cell: String in INTEGER_WIDTHS:
			for nullable in [false, true]:
				if key == "Long" and nullable:
					continue
				var name: String = ("optional" if nullable else "required") + key + "To" + cell
				var method := "echo_" + name
				var keys: Array = [MID, 9223372036854775807, "int64"] if key == "Long" else INTEGER_WIDTHS[key]
				var cells: Array = INTEGER_WIDTHS[cell]
				var hint: String = "godot_kotlin:%s_keys:%s_%s_key_map" % [keys[2], "nullable" if nullable else "nonnull", cells[2]]
				if key == "Long":
					hint = hint.replace("int64_keys:", "")
				if not properties.has(name) or properties[name].type != TYPE_DICTIONARY or not resource.has_method(method):
					continue
				if kotlin and properties[name].hint_string != hint:
					continue
				var strict: Dictionary[int, int] = {keys[0]: cells[0], keys[1]: cells[1]}
				var optional: Dictionary[int, Variant] = {keys[0]: cells[0], keys[1]: cells[1], 1: null}
				var expected: Dictionary = optional if nullable else strict
				var result: Variant = resource.callv(method, [expected])
				if not result is Dictionary or result != expected or result.get_typed_key_builtin() != TYPE_INT or result.get_typed_value_builtin() != (TYPE_NIL if nullable else TYPE_INT):
					continue
				resource.set(name, result)
				result.clear()
				if kotlin and resource.get(name) != expected:
					continue
				# Managed Dictionary assignment intentionally shares its reference. Supply a fresh value for persistence.
				if not kotlin:
					resource.set(name, expected.duplicate())
				if not shared_only:
					var wrong: Array = [{keys[0]: cells[0], keys[1]: 1.0}]
					if not nullable:
						wrong.append({keys[0]: null})
					if key not in ["ULong", "Long"]:
						wrong.append({keys[0]: cells[0], keys[1] + 1: cells[1]})
					if cell != "ULong":
						wrong.append({keys[0]: cells[0], keys[1]: cells[0] - 1})
						wrong.append({keys[0]: cells[0], keys[1]: cells[1] + 1})
					var rejected := true
					for bad: Dictionary in wrong:
						resource.set(name, bad)
						rejected = rejected and resource.get(name) == expected
					if key == cell:
						rejected = resource.callv(method, [wrong.back()]) == null and rejected
					if not rejected:
						continue
				saved[name] = expected
	var path := "user://integer-pairs-%d.res" % OS.get_process_id()
	if ResourceSaver.save(resource, path) != OK:
		return 0
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	if not loaded or DirAccess.remove_absolute(path) != OK:
		return 0
	var count := 0
	for name: String in saved:
		if loaded.get(name) == saved[name]:
			count += 1
	return count
