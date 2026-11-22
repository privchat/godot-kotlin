extends SceneTree

const RAW := [0, 9223372036854775807, -9223372036854775807 - 1, -2, -1]
const UNSIGNED := "0,9223372036854775807,9223372036854775808,18446744073709551614,18446744073709551615"
const SHARED_MARKER := "ULONG_ROWS_SHARED"

func _initialize() -> void:
	_probe.call_deferred()

func _storage_matches(resource: Resource, property: StringName, expected: Variant, extension: String) -> bool:
	var path := "user://ulong-rows-%s-%d.%s" % [property, OS.get_process_id(), extension]
	if ResourceSaver.save(resource, path) != OK:
		return false
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var removed := DirAccess.remove_absolute(path) == OK
	return removed and loaded != null and loaded.get(property) == expected

func _probe() -> void:
	var script := load("res://scripts/kotlin_ulong_rows.kt") as Script
	var resource := script.new() as Resource if script != null and script.can_instantiate() else null
	if resource == null:
		print("ULONG_ROWS_RESULT failures=1 cause=mount")
		quit(1)
		return
	var input: Array[int] = []
	input.assign(RAW)
	var input_map: Dictionary[String, Array] = {"values": input, "empty": []}
	var expected_map := {"values": RAW, "empty": []}
	var echoed: Variant = resource.call(&"echo_named_rows", input_map)
	var exact: bool = echoed == expected_map
	resource.set(&"namedRows", echoed)
	input[0] = 37
	var detached: bool = echoed == expected_map and resource.get(&"namedRows") == expected_map
	var unsigned: bool = resource.call(&"describe_named_rows") == UNSIGNED
	var text := _storage_matches(resource, &"namedRows", expected_map, "tres")
	var binary := _storage_matches(resource, &"namedRows", expected_map, "res")
	print(SHARED_MARKER, " exact=", exact, " detached=", detached, " unsigned=", unsigned,
		" text=", text, " binary=", binary)
	var passed := exact and detached and unsigned and text and binary
	if not "--shared-ulong-reference" in OS.get_cmdline_user_args():
		passed = _check_kotlin(resource, expected_map) and passed
		var owner: WeakRef = weakref(resource)
		resource = null
		passed = owner.get_ref() == null and passed
	print("ULONG_ROWS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)

func _check_kotlin(resource: Resource, expected_map: Dictionary) -> bool:
	var expected_rows := [RAW, []]
	var source: Array[Array] = []
	source.assign(expected_rows.duplicate(true))
	var rows: Variant = resource.call(&"echo_rows", source)
	var exact: bool = rows == expected_rows and rows.get_typed_builtin() == TYPE_ARRAY \
		and rows.all(func(row): return row.get_typed_builtin() == TYPE_INT)
	resource.set(&"rows", rows)
	if exact:
		source[0][0] = 37
		rows[0][1] = 37
		exact = resource.get(&"rows") == expected_rows
	var defaults: bool = resource.property_get_revert(&"rows") == [[0, -1], []] \
		and resource.property_get_revert(&"namedRows") == {"defaults": [-9223372036854775807 - 1]}
	var persisted := _storage_matches(resource, &"rows", expected_rows, "tres") \
		and _storage_matches(resource, &"rows", expected_rows, "res")
	var long_row: Array[int] = []
	long_row.resize(257)
	var malformed := [null, "7", 7.0, true, [7]]
	var refused := true
	for cell in malformed:
		var invalid_rows: Array[Array] = [[0], [cell]]
		var invalid_map := {"valid": [0], "invalid": [cell]}
		refused = resource.callv(&"echo_rows", [invalid_rows]) == null and refused
		refused = resource.callv(&"echo_named_rows", [invalid_map]) == null and refused
		resource.set(&"rows", invalid_rows)
		resource.set(&"namedRows", invalid_map)
		refused = resource.get(&"rows") == expected_rows and resource.get(&"namedRows") == expected_map and refused
	for invalid_map in [{0: [0]}, {"other": null}, {"other": long_row}]:
		refused = resource.callv(&"echo_named_rows", [invalid_map]) == null and refused
		resource.set(&"namedRows", invalid_map)
		refused = resource.get(&"namedRows") == expected_map and refused
	var oversized: Array[Array] = [long_row]
	refused = resource.callv(&"echo_rows", [oversized]) == null and refused
	resource.set(&"rows", oversized)
	refused = resource.get(&"rows") == expected_rows and refused
	var refused_return: bool = resource.call(&"oversized_return") == null
	var empty_rows: Array[Array] = []
	resource.set(&"rows", empty_rows)
	resource.set(&"namedRows", {})
	var cleared: bool = resource.get(&"rows").is_empty() and resource.get(&"namedRows").is_empty() \
		and resource.get(&"rows").get_typed_builtin() == TYPE_ARRAY
	print("ULONG_ROWS_KOTLIN exact=", exact, " defaults=", defaults, " persisted=", persisted,
		" refused=", refused, " refused_return=", refused_return, " cleared=", cleared)
	return exact and defaults and persisted and refused and refused_return and cleared
