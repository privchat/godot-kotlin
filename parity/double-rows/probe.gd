extends SceneTree

func _initialize() -> void:
	_probe.call_deferred()

func _probe() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_double_rows.kt"))
	var target := "user://double-rows-%d.tres" % OS.get_process_id()
	var exact := true
	var refused := true
	var detached := true
	var defaults := true
	var values := {}
	var presets := [
		[&"exactRows", &"kotlin_reverse_exact_rows", [0.10000000000000002, -1.2345678901234567e-250, 9.876543210987653e150], TYPE_FLOAT],
		[&"nullableRows", &"kotlin_reverse_nullable_rows", [null, -0.125, 9007199254740991.0], TYPE_NIL],
	]
	for preset in presets:
		var property: StringName = preset[0]
		var method: StringName = preset[1]
		var row: Array = preset[2]
		var builtin: int = preset[3]
		var initial: Variant = resource.get(property)
		defaults = defaults and _typed(initial, builtin) and initial == resource.property_get_revert(property)
		var source := [row.duplicate(), []]
		var reverse := row.duplicate()
		reverse.reverse()
		var result: Variant = resource.call(method, source)
		if not _typed(result, builtin) or result != [reverse, []]:
			exact = false
			continue
		var expected := source.duplicate(true)
		resource.set(property, source)
		source[0][0] = 0.0
		result[0].clear()
		detached = detached and resource.get(property) == expected
		var bad_inner: Array = []
		bad_inner.resize(257)
		bad_inner.fill(0.125)
		var bad_outer: Array = []
		bad_outer.resize(257)
		bad_outer.fill([])
		var bad: Array = [[[1]], [["0.125"]], [[INF]], [[NAN]], [0.125], [bad_inner], bad_outer]
		if builtin == TYPE_FLOAT:
			bad.append([[null]])
		for malformed in bad:
			refused = resource.callv(method, [malformed]) == null and refused
			resource.set(property, malformed)
			refused = refused and resource.get(property) == expected
		values[property] = [expected, builtin]
	var refused_return := resource.call("kotlin_nonfinite_rows") == null and resource.call("kotlin_oversized_rows") == null
	var saved := ResourceSaver.save(resource, target) == OK
	var loaded := ResourceLoader.load(target, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted := loaded != null and values.size() == presets.size()
	var cleared := true
	for property in values:
		var stored: Variant = loaded.get(property) if loaded else null
		persisted = persisted and stored == values[property][0] and _typed(stored, values[property][1])
		resource.set(property, [])
		var empty: Variant = resource.get(property)
		cleared = cleared and empty is Array and empty.is_empty() and empty.get_typed_builtin() == TYPE_ARRAY
	# The engine's text writer may normalize some IEEE values. Binary .res must preserve them.
	var signed_zero := PackedByteArray([0, 0, 0, 0, 0, 0, 0, 0x80]).decode_double(0)
	var subnormal := PackedByteArray([1, 0, 0, 0, 0, 0, 0, 0]).decode_double(0)
	var bit_rows := [[signed_zero, 0.10000000149011612, subnormal]]
	var bit_target := "user://double-rows-binary-%d.res" % OS.get_process_id()
	resource.set(&"exactRows", bit_rows)
	var binary_saved := ResourceSaver.save(resource, bit_target) == OK
	var binary := ResourceLoader.load(bit_target, "", ResourceLoader.CACHE_MODE_IGNORE) if binary_saved else null
	var binary_values: Variant = binary.get(&"exactRows") if binary else null
	var binary_persisted: bool = _typed(binary_values, TYPE_FLOAT) and binary_values.size() == 1 \
		and PackedFloat64Array(binary_values[0]).to_byte_array() == PackedFloat64Array(bit_rows[0]).to_byte_array()
	var binary_ref: WeakRef = weakref(binary)
	binary = null
	var first: WeakRef = weakref(resource)
	var second: WeakRef = weakref(loaded)
	resource = null
	loaded = null
	var cleaned := saved and DirAccess.remove_absolute(target) == OK and first.get_ref() == null and second.get_ref() == null and binary_saved and DirAccess.remove_absolute(bit_target) == OK \
		and binary_ref.get_ref() == null
	print("DOUBLE_ROWS exact=", exact, " refused=", refused, " refused_return=", refused_return, " defaults=", defaults,
		" detached=", detached, " persisted=", persisted, " binary_persisted=", binary_persisted, " cleared=", cleared, " cleaned=", cleaned)
	quit(0 if exact and refused and refused_return and defaults and detached and persisted and binary_persisted and cleared and cleaned else 1)

func _typed(values: Variant, builtin: int) -> bool:
	return values is Array and not values.is_empty() and values.get_typed_builtin() == TYPE_ARRAY \
		and values.all(func(row): return row is Array and row.get_typed_builtin() == builtin)
