extends SceneTree

func _initialize() -> void:
	_probe.call_deferred()

func _probe() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var args := OS.get_cmdline_user_args()
	var mode := "int32" if args.is_empty() else args[0]
	var modes := {"int8": [-128, 127], "uint8": [0, 255], "int16": [-32768, 32767], "uint16": [0, 65535],
		"int32": [-2147483648, 2147483647], "uint32": [0, 4294967295]}
	if not modes.has(mode):
		printerr("Unrecognized row map mode: ", mode)
		quit(1)
		return
	var minimum: int = modes[mode][0]
	var maximum: int = modes[mode][1]
	var type_name := ("UInt" if mode.begins_with("u") else "Int") + mode.trim_prefix("u").trim_prefix("int")
	var cases := [
		[&"editableNamedInt32Rows", &"kotlin_named_int32_rows", false, false],
		[&"editableNamedNullableInt32Rows", &"kotlin_named_nullable_int32_rows", false, true],
		[&"editableIndexedInt32Rows", &"kotlin_indexed_int32_rows", true, false],
		[&"editableIndexedNullableInt32Rows", &"kotlin_indexed_nullable_int32_rows", true, true],
		[&"editableEnumInt32Rows", &"kotlin_enum_int32_rows", true, false],
		[&"editableEnumNullableInt32Rows", &"kotlin_enum_nullable_int32_rows", true, true],
		[&"editableFlagsInt32Rows", &"kotlin_flags_int32_rows", true, false],
		[&"editableFlagsNullableInt32Rows", &"kotlin_flags_nullable_int32_rows", true, true],
	]
	var exact := true
	var detached := true
	var refused := true
	var bounded := true
	var staged := {}
	for fixture in cases:
		var name: StringName = StringName(str(fixture[0]).replace("Int32Rows", type_name + "Rows"))
		var method: StringName = StringName(str(fixture[1]).replace("int32_rows", mode + "_rows"))
		var integer_keys: bool = fixture[2]
		var nullable: bool = fixture[3]
		var main: Variant = 9007199254740993 if integer_keys else "雪🎮"
		var other: Variant = 9007199254740992 if integer_keys else "other"
		var rows := [minimum, null, maximum] if nullable else [minimum, maximum]
		var reversed := rows.duplicate()
		reversed.reverse()
		var source := {main: rows, other: []}
		var expected := source.duplicate(true)
		var output: Variant = resource.call(method, source)
		if not (output is Dictionary and output == {main: reversed, other: []}):
			exact = false
			continue
		var key_type := TYPE_INT if integer_keys else TYPE_STRING
		var row_type := TYPE_NIL if nullable else TYPE_INT
		exact = (exact and output.get_typed_key_builtin() == key_type and output.get_typed_value_builtin() == TYPE_ARRAY
			and output[main].get_typed_builtin() == row_type and output[other].get_typed_builtin() == row_type)
		resource.set(name, source)
		rows[0] = 11
		output[main][0] = 22
		detached = detached and resource.get(name) == expected and rows[rows.size() - 1] == maximum
		var at_limit := []
		at_limit.resize(256)
		at_limit.fill(maximum)
		var boundary: Variant = resource.call(method, {main: at_limit})
		bounded = bounded and boundary is Dictionary and boundary[main] == at_limit
		for invalid in [maximum + 1, minimum - 1, 1.0]:
			var bad := {main: [23], other: [invalid]}
			refused = resource.callv(method, [bad]) == null and refused
			resource.set(name, bad)
			refused = refused and resource.get(name) == expected
		if not nullable:
			resource.set(name, {main: [23], other: [null]})
			refused = refused and resource.get(name) == expected
		if mode.ends_with("8"):
			# PackedByteArray is a separate engine type, even when every cell would fit in the declared row.
			resource.set(name, {main: [23], other: PackedByteArray([1, 2])})
			refused = refused and resource.get(name) == expected
		staged[name] = [expected, key_type]
	var filename := "user://%s-row-maps-%d.tres" % [mode, OS.get_process_id()]
	var saved := ResourceSaver.save(resource, filename) == OK
	var loaded := ResourceLoader.load(filename, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted := loaded != null and staged.size() == cases.size()
	var cleared := true
	for name in staged:
		var outcome: Array = staged[name]
		persisted = persisted and loaded.get(name) == outcome[0]
		resource.set(name, {})
		var empty: Variant = resource.get(name)
		cleared = (cleared and empty is Dictionary and empty.is_empty()
			and empty.get_typed_key_builtin() == outcome[1] and empty.get_typed_value_builtin() == TYPE_ARRAY)
	var weak: WeakRef = weakref(resource)
	var loaded_weak: WeakRef = weakref(loaded)
	resource = null
	loaded = null
	var cleaned := (saved and DirAccess.remove_absolute(filename) == OK and weak.get_ref() == null
		and loaded_weak.get_ref() == null)
	print(mode.to_upper(), "_ROWS exact=", exact, " detached=", detached, " bounds=", bounded, " refused=", refused,
		" persisted=", persisted, " cleared=", cleared, " cleaned=", cleaned)
	quit(0 if exact and detached and bounded and refused and persisted and cleared and cleaned else 1)
