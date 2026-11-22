extends SceneTree

const HIGH := -9223372036854775807 - 1
const SIGNED_MAX := 9223372036854775807
const UNSIGNED := ("0:0;42:;9223372036854775807:18446744073709551615;"
	+ "9223372036854775808:9223372036854775808,0;18446744073709551615:9223372036854775807,18446744073709551615")
const PROPERTY := &"keyedRows"

func _initialize() -> void:
	_probe.call_deferred()

func _row(values: Array) -> Array[int]:
	var row: Array[int] = []
	row.assign(values)
	return row

func _wire() -> Dictionary[int, Array]:
	var rows: Dictionary[int, Array] = {}
	rows[-1] = _row([SIGNED_MAX, -1])
	rows[42] = _row([])
	rows[0] = _row([0])
	rows[HIGH] = _row([HIGH, 0])
	rows[SIGNED_MAX] = _row([-1])
	return rows

func _matches_wire(value: Variant, expected: Dictionary, binary_load: bool = false) -> bool:
	if (not value is Dictionary or value != expected or value.get_typed_key_builtin() != TYPE_INT
		or value.get_typed_value_builtin() != TYPE_ARRAY):
		return false
	for row: Array in value.values():
		var type := row.get_typed_builtin()
		# The stock .NET .res loader can drop inner type metadata. Actual cells must still be INT.
		if type != TYPE_INT and (not binary_load or type != TYPE_NIL):
			return false
		for cell: Variant in row:
			if typeof(cell) != TYPE_INT:
				return false
	return true

func _storage_matches(resource: Resource, expected: Dictionary, extension: String) -> bool:
	var path := "user://ulong-key-rows-%d.%s" % [OS.get_process_id(), extension]
	if ResourceSaver.save(resource, path) != OK:
		return false
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var removed := DirAccess.remove_absolute(path) == OK
	return (removed and loaded != null and loaded != resource
		and _matches_wire(loaded.get(PROPERTY), expected, extension == "res")
		and loaded.call("describe_keyed_rows") == UNSIGNED)

func _probe() -> void:
	var script := load("res://scripts/kotlin_ulong_key_rows.kt") as Script
	var resource := script.new() as Resource if script != null and script.can_instantiate() else null
	if resource == null:
		print("ULONG_KEY_ROWS_RESULT failures=1 cause=mount")
		quit(1)
		return
	var defaults := _matches_wire(resource.get(PROPERTY), {0: [0], -1: [HIGH]})
	var input := _wire()
	var expected := _wire()
	var echoed: Variant = resource.call("echo_keyed_rows", input)
	var exact := _matches_wire(echoed, expected)
	resource.set(PROPERTY, echoed)
	input[HIGH][0] = 37
	var detached := _matches_wire(echoed, expected) and _matches_wire(resource.get(PROPERTY), expected)
	var stored: Variant = resource.get(PROPERTY)
	var lookup: bool = stored is Dictionary and stored.get(HIGH) == [HIGH, 0] and stored.get(-1) == [SIGNED_MAX, -1]
	var unsigned: bool = resource.call("describe_keyed_rows") == UNSIGNED
	var text := _storage_matches(resource, expected, "tres")
	var binary := _storage_matches(resource, expected, "res")
	print("ULONG_KEY_ROWS_SHARED defaults=", defaults, " exact=", exact, " detached=", detached, " lookup=", lookup,
		" unsigned=", unsigned, " text=", text, " binary=", binary)
	var passed := defaults and exact and detached and lookup and unsigned and text and binary
	if not "--shared-ulong-key-reference" in OS.get_cmdline_user_args():
		passed = _check_kotlin(resource, expected) and passed
		var owner: WeakRef = weakref(resource)
		resource = null
		var released: bool = owner.get_ref() == null
		print("ULONG_KEY_ROWS_RELEASE owner=", released)
		passed = passed and released
	print("ULONG_KEY_ROWS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)

func _check_kotlin(resource: Resource, expected: Dictionary) -> bool:
	var reverted: Variant = resource.property_get_revert(PROPERTY)
	var defaults := _matches_wire(reverted, {0: [0], -1: [HIGH]})
	var snapshot: Variant = resource.get(PROPERTY)
	snapshot[HIGH][0] = 51
	snapshot.erase(-1)
	var snapshot_detached := _matches_wire(resource.get(PROPERTY), expected)
	var long_row := _row([])
	long_row.resize(257)
	var oversize: Dictionary[int, Array] = {}
	for index in range(257):
		oversize[index] = _row([index])
	var wrong_key_type: Dictionary[String, Array] = {"18446744073709551615": [1]}
	var bad: Array[Dictionary] = [
		{0: [0], "18446744073709551615": [1]},
		{0: [0], 1.25: [1]},
		{0: [0], true: [1]},
		wrong_key_type,
		{0: [0], HIGH: null},
		{0: [0], HIGH: [null]},
		{0: [0], HIGH: ["8"]},
		{0: [0], HIGH: [8.0]},
		{0: [0], HIGH: [true]},
		{0: [0], HIGH: [[8]]},
		{0: [0], HIGH: long_row},
		oversize,
	]
	var refused := true
	for malformed: Dictionary in bad:
		refused = resource.callv("echo_keyed_rows", [malformed]) == null and refused
		resource.set(PROPERTY, malformed)
		refused = _matches_wire(resource.get(PROPERTY), expected) and refused
	resource.set(PROPERTY, {})
	var cleared := _matches_wire(resource.get(PROPERTY), {})
	print("ULONG_KEY_ROWS_KOTLIN defaults=", defaults, " snapshot=", snapshot_detached,
		" refused=", refused, " cleared=", cleared)
	return defaults and snapshot_detached and refused and cleared
