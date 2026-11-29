extends SceneTree

const SCRIPT := "res://scripts/kotlin_nullable_ulong_rows.kt"
const LOW_BITS := -9223372036854775807 - 1
const PROPERTIES := [&"rows", &"namedRows", &"keyedRows", &"signedRows", &"signedNullableRows"]
const METHODS := [&"echo_rows", &"echo_named_rows", &"echo_keyed_rows", &"echo_signed_rows", &"echo_signed_nullable_rows"]
const DESCRIBE := [&"describe_rows", &"describe_named_rows", &"describe_keyed_rows", &"describe_signed_rows", &"describe_signed_nullable_rows"]
const EXPECTED := [
	"0,null,18446744073709551615;;9223372036854775808,null",
	"a:0,null,18446744073709551615;b:;c:9223372036854775808,null",
	"0:0,null,18446744073709551615;9223372036854775808:;18446744073709551615:9223372036854775808,null",
	"-9223372036854775808:18446744073709551615,9223372036854775808;-1:;9223372036854775807:0",
	"-9223372036854775808:null,18446744073709551615;-1:;9223372036854775807:9223372036854775808,null",
]

func _initialize() -> void:
	_probe.call_deferred()

func _values() -> Array:
	var rows: Array[Array] = [[0, null, -1], [], [LOW_BITS, null]]
	var names: Dictionary[String, Array] = {"a": [0, null, -1], "b": [], "c": [LOW_BITS, null]}
	var keys: Dictionary[int, Array] = {0: [0, null, -1], LOW_BITS: [], -1: [LOW_BITS, null]}
	var high := 9223372036854775807
	var nonnull: Array[int] = [-1, LOW_BITS]
	var empty: Array[int] = []
	var zero: Array[int] = [0]
	var signed_keys: Dictionary[int, Array] = {LOW_BITS: nonnull, -1: empty, high: zero}
	var signed_nullable: Dictionary[int, Array] = {LOW_BITS: [null, -1], -1: [], high: [LOW_BITS, null]}
	return [rows, names, keys, signed_keys, signed_nullable]

func _shape(value: Variant, index: int, typed_nonnull: bool = true) -> bool:
	if index == 0 and (not value is Array or value.get_typed_builtin() != TYPE_ARRAY):
		return false
	if index != 0 and (not value is Dictionary or value.get_typed_value_builtin() != TYPE_ARRAY
		or value.get_typed_key_builtin() != (TYPE_STRING if index == 1 else TYPE_INT)):
		return false
	var rows: Array = value if index == 0 else value.values()
	for row: Array in rows:
		if row.get_typed_builtin() != (TYPE_INT if index == 3 and typed_nonnull else TYPE_NIL):
			return false
		for cell: Variant in row:
			if typeof(cell) != TYPE_INT and (index == 3 or cell != null):
				return false
	return true

func _storage(resource: Resource, values: Array, extension: String) -> bool:
	var path := "user://nullable-ulong-rows-%d.%s" % [OS.get_process_id(), extension]
	if ResourceSaver.save(resource, path) != OK:
		return false
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var removed := DirAccess.remove_absolute(path) == OK
	# The official .NET binary loader preserves the signed keys and unsigned bits,
	# but materializes nested Array<ulong> elements as untyped arrays.
	var typed_nonnull := extension != "res" or not SCRIPT.ends_with(".cs")
	return removed and loaded != null and loaded != resource and _matches(loaded, values, typed_nonnull)

func _matches(resource: Resource, values: Array, typed_nonnull: bool = true) -> bool:
	for index in PROPERTIES.size():
		var output: Variant = resource.get(PROPERTIES[index])
		if not _shape(output, index, typed_nonnull) or output != values[index] or resource.call(DESCRIBE[index]) != EXPECTED[index]:
			return false
	return true

func _probe() -> void:
	var script := load(SCRIPT) as Script
	var resource := script.new() as Resource if script != null and script.can_instantiate() else null
	if resource == null:
		print("NULLABLE_ULONG_ROWS_RESULT failures=1 mount=false")
		quit(1)
		return
	for method: StringName in METHODS:
		if not resource.has_method(method):
			print("NULLABLE_ULONG_ROWS_RESULT failures=1 missing_method=", method)
			quit(1)
			return
	var defaults: bool = (resource.get(PROPERTIES[0]) == [[null, -1], []]
		and resource.get(PROPERTIES[1]) == {"default": [LOW_BITS, null]}
		and resource.get(PROPERTIES[2]) == {0: [null, 0], -1: [LOW_BITS, null]}
		and resource.get(PROPERTIES[3]) == {-9223372036854775807: [-1], -1: [0]}
		and resource.get(PROPERTIES[4]) == {-9223372036854775807: [null], -1: [LOW_BITS, null]})
	var input := _values()
	var echoes := []
	var exact := true
	for index in PROPERTIES.size():
		var echoed: Variant = resource.call(METHODS[index], input[index])
		exact = _shape(echoed, index) and echoed == input[index] and exact
		echoes.append(echoed)
		resource.set(PROPERTIES[index], echoed)
	input[0][0][2] = 37
	input[1]["a"][2] = 37
	input[2][0][2] = 37
	input[3][LOW_BITS][0] = 37
	input[4][LOW_BITS][1] = 37
	var values := _values()
	var detached := echoes == values and _matches(resource, values)
	var binary := _storage(resource, values, "res")
	var text := _storage(resource, values, "tres")
	var released_id := resource.get_instance_id()
	var kotlin := not SCRIPT.ends_with(".cs")
	var refused := true
	var cleared := true
	if kotlin and "--shared-nullable-ulong" not in OS.get_cmdline_user_args():
		for index in PROPERTIES.size():
			var snapshot: Variant = resource.get(PROPERTIES[index])
			snapshot.clear()
			refused = _matches(resource, values) and refused
		var bad := [
			[[[0, null], [1.0]], [[0, null], null], [[0, null], ["1"]]],
			[{"a": [0, null], "b": [false]}, {"a": null}, {1: [0, null]}],
			[{0: [0, null], LOW_BITS: [true]}, {0: null}, {"0": [0, null]}],
			[{LOW_BITS: [-1], -1: [null]}, {LOW_BITS: [-1], -1: [1.0]}, {"-1": [-1]}],
			[{LOW_BITS: [null], -1: [false]}, {LOW_BITS: [null], -1: null}, {"-1": [null]}],
		]
		for index in PROPERTIES.size():
			for malformed: Variant in bad[index]:
				refused = resource.callv(METHODS[index], [malformed]) == null and refused
				resource.set(PROPERTIES[index], malformed)
				refused = _matches(resource, values) and refused
		for index in PROPERTIES.size():
			resource.set(PROPERTIES[index], [] if index == 0 else {})
			var empty: Variant = resource.get(PROPERTIES[index])
			cleared = _shape(empty, index) and empty.is_empty() and cleared
		print("NULLABLE_ULONG_ROWS_KOTLIN refused=", refused, " cleared=", cleared)
	if not kotlin:
		resource.call("dispose_reference")
	resource = null
	var released := not is_instance_id_valid(released_id)
	print("NULLABLE_ULONG_ROWS_SHARED defaults=", defaults, " exact=", exact, " detached=", detached,
		" text=", text, " binary=", binary, " released=", released)
	var flat := _flat_variant_bits(kotlin)
	var passed: bool = defaults and exact and detached and text and binary and released and refused and cleared and flat
	print("NULLABLE_ULONG_ROWS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)

func _flat_variant_bits(kotlin: bool) -> bool:
	var source := "res://scripts/kotlin_resource_lifecycle.kt" if kotlin else SCRIPT
	var resource := (load(source) as Script).new() as Resource
	var field := &"optionalLongs" if kotlin else &"flatBits"
	var method := &"kotlin_nullable_longs" if kotlin else &"reverse_bits"
	var slots := [null, 0, LOW_BITS, -1]
	var reversed := slots.duplicate()
	reversed.reverse()
	if not resource or resource.callv(method, [slots]) != reversed:
		return false
	resource.set(field, slots)
	var path := "user://flat-uint64-bits-%d.res" % OS.get_process_id()
	if ResourceSaver.save(resource, path) != OK:
		return false
	var restored := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var removed := DirAccess.remove_absolute(path) == OK
	if not restored or not removed:
		return false
	var values: Variant = restored.get(field)
	if not values is Array or values.get_typed_builtin() != TYPE_NIL or values != slots:
		return false
	var bits := "null,0,%s,%s" % [String.num_uint64(values[2]), String.num_uint64(values[3])]
	if not kotlin:
		return restored.call("describe_bits") == bits
	return bits == "null,0,9223372036854775808,18446744073709551615"
