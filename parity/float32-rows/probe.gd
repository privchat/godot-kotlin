extends SceneTree

const CASES := [
	[&"rows", &"echo_rows", null],
	[&"strings", &"echo_strings", "edited"],
	[&"integers", &"echo_integers", 9007199254740993],
	[&"errors", &"echo_errors", ERR_UNAVAILABLE],
	[&"unsignedKeys", &"echo_unsigned_keys", -1],
]
const NULLABLE_CASES := [
	[&"nullableRows", &"echo_nullable_rows", null],
	[&"nullableStrings", &"echo_nullable_strings", "edited"],
	[&"nullableIntegers", &"echo_nullable_integers", 9007199254740993],
	[&"nullableErrors", &"echo_nullable_errors", ERR_UNAVAILABLE],
	[&"nullableUnsignedKeys", &"echo_nullable_unsigned_keys", -1],
]

func _initialize() -> void:
	_probe.call_deferred()

func _float32(bits: int) -> float:
	var bytes := PackedByteArray()
	bytes.resize(4)
	bytes.encode_u32(0, bits)
	return bytes.decode_float(0)

func _same_bits(expected: Array, actual: Variant) -> bool:
	if not actual is Array or actual.size() != expected.size():
		return false
	for i in expected.size():
		if typeof(actual[i]) != typeof(expected[i]):
			return false
		if expected[i] == null:
			continue
		if PackedFloat64Array([actual[i]]).to_byte_array() != PackedFloat64Array([expected[i]]).to_byte_array():
			return false
	return true

func _shape(key: Variant, row: Array) -> Variant:
	return [row, []] if key == null else {key: row}

func _row(key: Variant, shape: Variant) -> Variant:
	if key == null:
		return shape[0] if shape is Array and shape.size() == 2 and shape[1] == [] else null
	return shape.get(key) if shape is Dictionary else null

func _same_resource_rows(resource: Resource, cases: Array, expected: Array) -> bool:
	for row_case: Array in cases:
		if not _same_bits(expected, _row(row_case[2], resource.get(row_case[0]))):
			return false
	return true

func _round_trip(resource: Resource, cases: Array, expected: Array, extension: String) -> bool:
	var path := "user://float32-rows-%d.%s" % [OS.get_process_id(), extension]
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var matches := loaded != null and _same_resource_rows(loaded, cases, expected)
	loaded = null
	return saved and DirAccess.remove_absolute(path) == OK and matches

func _probe() -> void:
	var script := load("res://scripts/kotlin_float32_rows.kt") as Script
	var csharp := "--csharp-float32-reference" in OS.get_cmdline_user_args()
	var resource := script.new() as Resource if script and script.can_instantiate() else null
	if resource == null or resource.call("kotlin_state") != "script=Float32Rows":
		print("FLOAT32_ROWS_RESULT failures=1 cause=mount")
		quit(1)
		return
	var exact_input: Array[float] = []
	for bits: int in [0, 0x80000000, 1, 0x80000001, 0x007fffff, 0x00800000,
			0x3dcccccd, 0x3f800001, 0x4b800001, 0x7f7fffff, 0xff7fffff]:
		exact_input.append(_float32(bits))
	var exact := true
	var typed := true
	var detached := true
	for row_case: Array in CASES:
		var row := exact_input.duplicate()
		var echoed: Variant = resource.call(row_case[1], _shape(row_case[2], row))
		var returned: Variant = _row(row_case[2], echoed)
		exact = exact and _same_bits(exact_input, returned)
		typed = typed and returned is Array and returned.get_typed_builtin() == TYPE_FLOAT
		resource.set(row_case[0], echoed)
		row[0] = 42.0
		detached = detached and _same_bits(exact_input, _row(row_case[2], resource.get(row_case[0])))
	var unsigned := _same_bits(exact_input, resource.call(&"unsigned_lookup", -1))
	var unsigned_shape := {-1: exact_input, 0: [0.125], -9223372036854775807 - 1: [-0.25]}
	var unsigned_echo: Variant = resource.call(&"echo_unsigned_keys", unsigned_shape)
	unsigned = unsigned and unsigned_echo is Dictionary and unsigned_echo.size() == unsigned_shape.size()
	for key: int in unsigned_shape:
		unsigned = unsigned and _same_bits(unsigned_shape[key], unsigned_echo.get(key))
	var binary := _round_trip(resource, CASES, exact_input, "res")
	var text_input := [0.125, -0.25, 32.0]
	for row_case: Array in CASES:
		resource.set(row_case[0], resource.call(row_case[1], _shape(row_case[2], text_input)))
	var text := _round_trip(resource, CASES, text_input, "tres")
	var rounded_input := [0.1, -0.1, 16777217.0]
	var rounded_expected := [_float32(0x3dcccccd), _float32(0xbdcccccd), 16777216.0]
	var rounded := _same_bits(rounded_expected, _row(null, resource.call(&"echo_rows", _shape(null, rounded_input))))
	print("FLOAT32_ROWS_SHARED exact=", exact, " typed=", typed, " detached=", detached,
		" binary=", binary, " text=", text, " rounded=", rounded, " unsigned=", unsigned)
	var passed := exact and typed and detached and binary and text and rounded and unsigned
	if not csharp:
		passed = _check_kotlin(resource) and passed
	print("FLOAT32_ROWS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)

func _check_kotlin(resource: Resource) -> bool:
	var nullable_input := [null, -0.1, _float32(0x80000000), _float32(1)]
	var expected := [null, _float32(0xbdcccccd), _float32(0x80000000), _float32(1)]
	var nullable := true
	var refused := true
	var defaults := true
	var cleared := true
	for row_case: Array in NULLABLE_CASES:
		var key: Variant = row_case[2]
		var defaults_value: Variant = resource.get(row_case[0])
		defaults = defaults and defaults_value == resource.property_get_revert(row_case[0])
		var shape: Variant = _shape(key, nullable_input.duplicate())
		var result: Variant = resource.call(row_case[1], shape)
		var values: Variant = _row(key, result)
		nullable = nullable and _same_bits(expected, values) and values.get_typed_builtin() == TYPE_NIL
		resource.set(row_case[0], result)
	# An invalid second row must leave an already populated export unchanged.
	for row_case: Array in CASES + NULLABLE_CASES:
		var key: Variant = row_case[2]
		var original: Variant = resource.get(row_case[0])
		var invalid_rows := [[3.5e38], [INF], [NAN], [1.0e-60], [-1.0e-60], ["0.1"]]
		if row_case in CASES:
			invalid_rows.append([null])
		for invalid: Array in invalid_rows:
			var rejected_shape: Variant = [[-0.125], invalid] if key == null else {key: [-0.125],
				"bad" if key is String else 0: invalid}
			refused = resource.callv(row_case[1], [rejected_shape]) == null and refused
			resource.set(row_case[0], rejected_shape)
			refused = refused and resource.get(row_case[0]) == original
	var binary := _round_trip(resource, NULLABLE_CASES, expected, "res")
	var refused_return: bool = resource.call("invalid_return") == null
	for row_case: Array in CASES + NULLABLE_CASES:
		resource.set(row_case[0], [] if row_case[2] == null else {})
		var empty: Variant = resource.get(row_case[0])
		cleared = cleared and empty != null and empty.is_empty()
	print("FLOAT32_ROWS_KOTLIN nullable=", nullable, " refused=", refused, " defaults=", defaults,
		" binary=", binary, " refused_return=", refused_return, " cleared=", cleared)
	return nullable and refused and defaults and binary and refused_return and cleared
