extends SceneTree

func _initialize() -> void:
	_probe.call_deferred()

func _probe() -> void:
	var args := OS.get_cmdline_user_args()
	var key_kind := args[0] if not args.is_empty() else "int32"
	var profiles := {
		"int8": [-128, 127, [-129, 128, "0", 1.5]],
		"uint8": [128, 255, [-1, -128, 256, "0", 1.5]],
		"int16": [-32768, 32767, [-32769, 32768, "0", 1.5]],
		"uint16": [32768, 65535, [-1, -32768, 65536, "0", 1.5]],
		"int32": [-2147483648, 2147483647, [-2147483649, 2147483648, "0"]],
		"uint32": [2147483648, 4294967295, [-1, -2147483648, 4294967296, "0", 1.5]],
	}
	if not profiles.has(key_kind):
		printerr("Unrecognized row key width: ", key_kind)
		quit(1)
		return
	var profile: Array = profiles[key_kind]
	var low: int = profile[0]
	var high: int = profile[1]
	var invalid_keys: Array = profile[2]
	var unsigned := key_kind.begins_with("u")
	var has_narrow_fixture := key_kind in ["int8", "uint8", "int16", "uint16"]
	var resource := Resource.new()
	var script_path := "res://scripts/kotlin_narrow_row_keys.kt" if has_narrow_fixture else "res://scripts/kotlin_resource_lifecycle.kt"
	resource.set_script(load(script_path))
	var fixtures := [
		[&"int32KeyLongRows", &"kotlin_int32_key_long_rows", [9007199254740993, -9223372036854775807 - 1], TYPE_INT],
		[&"int32KeyTextRows", &"kotlin_int32_key_text_rows", ["雪🎮", null, ""], TYPE_NIL],
		[&"int32KeyUInt8Rows", &"kotlin_int32_key_uint8_rows", [255, 0], TYPE_INT],
		[&"int32KeyEnumRows", &"kotlin_int32_key_enum_rows", [ERR_INVALID_DATA, null], TYPE_NIL],
	]
	var exact := true
	var detached := true
	var refused := true
	var reverted := true
	var staged := {}
	for fixture in fixtures:
		var property := StringName(str(fixture[0]).replace("int32", key_kind))
		var method := StringName(str(fixture[1]).replace("int32", key_kind))
		var row: Array = fixture[2]
		var initial: Variant = resource.get(property)
		var revert: Variant = resource.property_get_revert(property)
		reverted = reverted and resource.property_can_revert(property) and initial == revert
		var reverse := row.duplicate()
		reverse.reverse()
		var source := {low: row.duplicate(), high: []}
		var returned := {low: reverse, high: []}
		if unsigned:
			source[0] = []
			returned[0] = []
		var expected := source.duplicate(true)
		var answer: Variant = resource.call(method, source)
		if not (answer is Dictionary and answer == returned):
			exact = false
			continue
		exact = exact and _typed_map(answer) and answer[low].get_typed_builtin() == fixture[3]
		resource.set(property, source)
		source[low][0] = null
		answer[low].clear()
		detached = detached and resource.get(property) == expected
		# Signed reinterpretation would alias the in-range key values before a width check.
		for invalid in invalid_keys:
			var sibling := high
			if invalid is int:
				if unsigned:
					sibling = invalid & high
				elif invalid > high:
					sibling = low
			var malformed := {sibling: row, invalid: []}
			refused = resource.callv(method, [malformed]) == null and refused
			resource.set(property, malformed)
			refused = refused and resource.get(property) == expected
		if has_narrow_fixture:
			# Container NIL is refused even for a nullable cell type.
			refused = resource.callv(method, [null]) == null and refused
			resource.set(property, null)
			refused = refused and resource.get(property) == expected
		staged[property] = expected
	var filename := "user://%s-row-keys-%d.tres" % [key_kind, OS.get_process_id()]
	var saved := ResourceSaver.save(resource, filename) == OK
	var loaded := ResourceLoader.load(filename, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted := loaded != null and staged.size() == fixtures.size()
	var cleared := true
	for property in staged:
		persisted = persisted and loaded.get(property) == staged[property] and _typed_map(loaded.get(property))
		resource.set(property, {})
		var empty: Variant = resource.get(property)
		cleared = cleared and _typed_map(empty) and empty.is_empty()
		if has_narrow_fixture:
			var default_value: Variant = resource.property_get_revert(property)
			resource.set(property, default_value)
			reverted = reverted and not default_value.is_empty() and resource.get(property) == default_value
	var original_ref: WeakRef = weakref(resource)
	var loaded_ref: WeakRef = weakref(loaded)
	resource = null
	loaded = null
	var cleaned := saved and DirAccess.remove_absolute(filename) == OK and original_ref.get_ref() == null \
		and loaded_ref.get_ref() == null
	print(key_kind.to_upper(), "_ROW_KEYS exact=", exact, " detached=", detached, " refused=", refused, " reverted=", reverted,
		" persisted=", persisted, " cleared=", cleared, " cleaned=", cleaned)
	quit(0 if exact and detached and refused and reverted and persisted and cleared and cleaned else 1)

func _typed_map(value: Variant) -> bool:
	return value is Dictionary and value.get_typed_key_builtin() == TYPE_INT \
		and value.get_typed_value_builtin() == TYPE_ARRAY
