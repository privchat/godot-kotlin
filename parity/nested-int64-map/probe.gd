extends SceneTree

func _initialize() -> void:
	call_deferred("_probe")

func _probe() -> void:
	var holder := Node2D.new()
	holder.set_script(load("res://scripts/container_meta_store.kt"))
	var id := holder.get_instance_id()
	if not holder.has_method("kotlin_exact_groups"):
		holder.free()
		print("NESTED_INT64_MAP available=false")
		quit(1)
		return

	var managed_reference := holder.has_method("nested_int64_reference")
	var high: int = 9007199254740993
	var lowest: int = -9223372036854775807 - 1
	var highest: int = 9223372036854775807
	var source := {"main": {high: lowest, -high: highest, 0: null}, "empty": {}}
	var result: Variant = holder.call("kotlin_exact_groups", source)
	var empty: Variant = holder.call("kotlin_exact_groups", {})
	var exact: bool = (
		result is Dictionary and result.has("main") and result.get("empty") == {}
		and result["main"].get(high) == lowest and result["main"].get(-high) == highest
		and result["main"].has(0) and result["main"][0] == null and empty is Dictionary and empty.is_empty()
	)
	var typed: bool = (
		exact and result.get_typed_key_builtin() == TYPE_STRING
		and result.get_typed_value_builtin() == TYPE_DICTIONARY
		and result["main"].get_typed_key_builtin() == TYPE_INT and result["main"].get_typed_value_builtin() == TYPE_NIL
	)
	source["main"][high] = 77
	var detached: bool = exact and result["main"][high] == lowest
	if detached:
		result["main"][high] = 88
		detached = source["main"][high] == 77

	var oversized := {}
	for i in range(257):
		oversized[i] = i
	var bad_inputs := [
		{&"main": {1: 2}},
		{"main": {1.5: 2}},
		{"valid": {1: 2}, "invalid": {1: true}},
		{"main": null},
		{"main": oversized},
	]
	var refused := true
	for value in bad_inputs:
		refused = holder.callv("kotlin_exact_groups", [value]) == null and refused
	refused = refused and holder.call("kotlin_group_calls") == 2
	var wide_return: Variant = holder.call("kotlin_oversized_groups")
	var recovery: Variant = holder.call("kotlin_exact_groups", {"main": {high: 11}})
	var recovered: bool = recovery is Dictionary and recovery["main"][high] == 11
	var shapes := _probe_other_group_shapes(holder, managed_reference)
	var full_unsigned := _probe_unsigned_groups(holder, managed_reference)
	var mixed := _probe_mixed_groups(holder, managed_reference)
	var integral_unsigned := _probe_integral_unsigned_groups(holder, managed_reference)
	holder.free()
	var released := not is_instance_id_valid(id)
	print("NESTED_INT64_MAP exact=", exact, " typed=", typed, " detached=", detached,
		" refused=", refused, " return_refused=", wide_return == null, " recovered=", recovered, " released=", released)
	quit(0 if exact and typed != managed_reference and detached and refused and wide_return == null and recovered and released and shapes and full_unsigned and integral_unsigned and mixed else 1)


func _probe_other_group_shapes(holder: Node2D, managed_reference: bool) -> bool:
	var wide := 9007199254740993
	var minimum := -9223372036854775807 - 1
	var maximum := 9223372036854775807
	var cases := [
		[&"kotlin_named_int64_groups", false, false],
		[&"kotlin_indexed_nullable_int64_groups", true, true],
		[&"kotlin_indexed_int64_groups", true, false],
	]
	var exact := true
	var typed := true
	var detached := true
	var bounded := true
	var refused := true
	for fixture in cases:
		var method: StringName = fixture[0]
		var integer_keys: bool = fixture[1]
		var nullable: bool = fixture[2]
		var main: Variant = wide if integer_keys else "组🎮"
		var other: Variant = wide - 1 if integer_keys else "empty"
		var row := {wide: minimum, wide - 1: maximum, -7: null if nullable else 0}
		var source := {main: row, other: {}}
		var expected := source.duplicate(true)
		var result: Variant = holder.call(method, source)
		var empty: Variant = holder.call(method, {})
		if not (result is Dictionary and result == expected and empty is Dictionary and empty.is_empty()):
			exact = false
			continue
		var outer_key := TYPE_INT if integer_keys else TYPE_STRING
		var cell_type := TYPE_NIL if nullable else TYPE_INT
		typed = (typed and result.get_typed_key_builtin() == outer_key
			and result.get_typed_value_builtin() == TYPE_DICTIONARY
			and result[main].get_typed_key_builtin() == TYPE_INT
			and result[main].get_typed_value_builtin() == cell_type
			and empty.get_typed_key_builtin() == outer_key
			and empty.get_typed_value_builtin() == TYPE_DICTIONARY)
		row[wide] = 12
		detached = detached and result == expected
		result[main][wide] = 13
		detached = detached and row[wide] == 12
		var edge_row := {}
		var edge_map := {}
		for index in range(256):
			edge_row[index] = index
			var key: Variant = index if integer_keys else str(index)
			edge_map[key] = edge_row if index == 255 else {}
		bounded = bounded and holder.call(method, edge_map) == edge_map
		edge_map[256 if integer_keys else "256"] = {}
		var wrong_key: Variant = "invalid" if integer_keys else &"invalid"
		var wrong_cell: Variant = true if nullable else null
		refused = holder.callv(method, [{main: {1: 2}, wrong_key: {3: 4}}]) == null and refused
		refused = holder.callv(method, [{main: {1: 2}, other: {3: wrong_cell}}]) == null and refused
		refused = holder.callv(method, [edge_map]) == null and refused
	print("NESTED_INT64_VARIANTS exact=", exact, " typed=", typed, " detached=", detached,
		" bounded=", bounded, " refused=", refused)
	return exact and typed != managed_reference and detached and bounded and refused


func _probe_unsigned_groups(holder: Node2D, managed_reference: bool) -> bool:
	var high := -9223372036854775807 - 1
	var source := {"wide": {0: -1, high: 2, -1: high}, "名字🎮": {}}
	var expected := source.duplicate(true)
	var plain: Variant = holder.call("kotlin_named_ulong_groups", source)
	var order: Variant = holder.call("kotlin_ulong_group_order", source)
	var nullable: Variant = holder.call("kotlin_named_nullable_ulong_groups", {"empty": {}, "wide": {0: null, -1: -1}})
	var unsigned_order: bool = order == "0:18446744073709551615|18446744073709551615:9223372036854775808"
	var exact: bool = plain == expected and nullable == {"empty": {}, "wide": {0: null, -1: -1}}
	var detached := false
	var native_shape := managed_reference
	if exact:
		if not managed_reference:
			native_shape = (plain.get_typed_key_builtin() == TYPE_STRING and plain.get_typed_value_builtin() == TYPE_DICTIONARY
				and plain["wide"].get_typed_key_builtin() == TYPE_INT and plain["wide"].get_typed_value_builtin() == TYPE_INT
				and nullable["wide"].get_typed_key_builtin() == TYPE_INT and nullable["wide"].get_typed_value_builtin() == TYPE_NIL)
		source["wide"][0] = 11
		detached = plain == expected
		plain["wide"][-1] = 12
		detached = detached and source["wide"][-1] == high
	var refused: bool = holder.callv("kotlin_named_ulong_groups", [{"wide": {0: null}}]) == null
	refused = holder.callv("kotlin_named_nullable_ulong_groups", [{"valid": {0: -1}, "bad": {1.5: high}}]) == null and refused
	refused = holder.callv("kotlin_named_nullable_ulong_groups", [{"valid": {0: -1}, "bad": {1: false}}]) == null and refused
	print("NESTED_ULONG_MAP exact=", exact, " unsigned_order=", unsigned_order, " detached=", detached,
		" binding_shape=", native_shape, " refused=", refused)
	return exact and unsigned_order and detached and native_shape and refused


func _probe_integral_unsigned_groups(holder: Node2D, managed_reference: bool) -> bool:
	var high := -9223372036854775807 - 1
	var low := 0
	var both := {low: {high: -1}, -1: {0: 2, -1: high}}
	var order: Variant = holder.call("kotlin_unsigned_index_order", both)
	var unsigned_order: bool = order == "0|18446744073709551615|18446744073709551615:9223372036854775808"
	var tests := [
		[&"kotlin_indexed_ulong_groups", false], [&"kotlin_indexed_nullable_ulong_groups", true],
		[&"kotlin_unsigned_key_groups", false], [&"kotlin_unsigned_key_nullable_groups", true],
	]
	var exact := true
	var detached := true
	var native_shape := true
	for test in tests:
		var method: StringName = test[0]
		var nullable: bool = test[1]
		var value: Variant = null if nullable else -1
		var source := {0: {}, high: {-1: value, high: -1}, -1: {0: high}}
		var original := source.duplicate(true)
		var result: Variant = holder.call(method, source)
		exact = exact and result == original
		if result is not Dictionary or not result.has(high):
			detached = false
			native_shape = false
			continue
		if not managed_reference:
			native_shape = (native_shape and result.get_typed_key_builtin() == TYPE_INT
				and result.get_typed_value_builtin() == TYPE_DICTIONARY and result[high].get_typed_key_builtin() == TYPE_INT
				and result[high].get_typed_value_builtin() == (TYPE_NIL if nullable else TYPE_INT))
		source[high][-1] = 0
		detached = detached and result == original
		result[high][high] = 11
		detached = detached and source[high][high] == -1
	var refused: bool = holder.callv("kotlin_unsigned_key_groups", [{1: {0: 1}, "wrong": {0: 1}}]) == null
	refused = holder.callv("kotlin_unsigned_key_groups", [{1: {0: null}}]) == null and refused
	refused = holder.callv("kotlin_indexed_nullable_ulong_groups", [{1: {false: 2}}]) == null and refused
	print("NESTED_INTEGRAL_ULONG_MAP exact=", exact, " unsigned_order=", unsigned_order, " detached=", detached,
		" binding_shape=", native_shape, " refused=", refused)
	return exact and unsigned_order and detached and native_shape and refused

func _probe_mixed_groups(holder: Node, managed: bool) -> bool:
	var count := 0
	var exact := true
	var rejected := true
	var detached := true
	var shape := true
	var minimum := -9223372036854775807 - 1
	for outer in ["string", "long", "ulong"]:
		for inner in ["long", "ulong"]:
			for cell in ["long", "ulong"]:
				if inner == cell and not (outer == "ulong" and inner == "long"):
					continue
				for nullable in [false, true]:
					var method := "group_%s_%s_%s_%s" % [outer, inner, cell, "nullable" if nullable else "nonnull"]
					if not holder.has_method(method):
						print("NESTED_MIXED_MISSING ", method)
						return false
					var key: Variant = "名字🎮" if outer == "string" else -1
					var values := {-1: minimum, minimum: 9007199254740993, 0: null if nullable else -1}
					var argument := {key: values}
					var expected := argument.duplicate(true)
					var actual: Variant = holder.call(method, argument)
					var empty: Variant = holder.call(method, {})
					if not actual is Dictionary or not actual.has(key):
						return false
					exact = exact and actual == expected and empty is Dictionary and empty.is_empty()
					shape = shape and actual.get_typed_key_builtin() == (TYPE_NIL if managed else (TYPE_STRING if outer == "string" else TYPE_INT))
					shape = shape and actual[key].get_typed_value_builtin() == (TYPE_NIL if managed or nullable else TYPE_INT)
					values[-1] = 17
					detached = detached and actual[key][-1] == minimum
					actual[key][minimum] = 42
					detached = detached and values[minimum] == 9007199254740993
					var bad := {key: {1: 2, -1: false if nullable else null}}
					rejected = holder.callv(method, [bad]) == null and rejected
					count += 1
	print("NESTED_MIXED_GROUPS cases=", count, " exact=", exact, " shape=", shape, " detached=", detached, " refused=", rejected)
	return count == 14 and exact and shape and detached and rejected
