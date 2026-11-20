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
	holder.free()
	var released := not is_instance_id_valid(id)
	print("NESTED_INT64_MAP exact=", exact, " typed=", typed, " detached=", detached,
		" refused=", refused, " return_refused=", wide_return == null, " recovered=", recovered, " released=", released)
	quit(0 if exact and typed != managed_reference and detached and refused and wide_return == null and recovered and released else 1)
