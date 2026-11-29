extends SceneTree

func _initialize() -> void:
	call_deferred("_probe")

func _shape(value: Variant, outer_type: int, cell_type: int) -> bool:
	return value is Dictionary and value.get_typed_key_builtin() == outer_type 		and value.get_typed_value_builtin() == TYPE_DICTIONARY 		and value.values().all(func(group): return group is Dictionary and group.get_typed_key_builtin() == TYPE_INT 			and group.get_typed_value_builtin() == cell_type)

func _probe() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var id := resource.get_instance_id()
	var wide := 9007199254740993
	var minimum := -9223372036854775807 - 1
	var maximum := 9223372036854775807
	var cases := [
		[&"exactIntegerGroups", false, true],
		[&"exactNamedIntegerGroups", false, false],
		[&"exactIndexedNullableIntegerGroups", true, true],
		[&"exactIndexedIntegerGroups", true, false],
		[&"exactUnsignedGroups", false, false, true],
		[&"exactNullableUnsignedGroups", false, true, true],
		[&"exactIndexedUnsignedGroups", true, false, true],
		[&"exactIndexedNullableUnsignedGroups", true, true, true],
		[&"exactUnsignedKeyGroups", true, false, true, true],
		[&"exactNullableUnsignedKeyGroups", true, true, true, true],
	]
	var defaults := true
	var exact := true
	var refused := true
	var detached := true
	var desired_values := {}
	for fixture in cases:
		var name: StringName = fixture[0]
		var integer_keys: bool = fixture[1]
		var nullable: bool = fixture[2]
		var unsigned: bool = fixture.size() > 3
		var unsigned_outer: bool = fixture.size() > 4
		var original_key: Variant = -1 if unsigned_outer else (wide if integer_keys else "wide")
		var other_key: Variant = 0 if integer_keys else "empty"
		var update_key: Variant = minimum if unsigned_outer else (wide - 1 if integer_keys else "名字🎮")
		var cell_type := TYPE_NIL if nullable else TYPE_INT
		var outer_type := TYPE_INT if integer_keys else TYPE_STRING
		var initial: Variant = resource.get(name)
		var initial_cell: Variant = null if nullable else 0
		var initial_group := {-1: minimum, 0: initial_cell} if unsigned else {wide: -maximum, -7: initial_cell}
		defaults = defaults and initial == {original_key: initial_group, other_key: {}} and _shape(initial, outer_type, cell_type)
		resource.set(name, {update_key: {1: 2}, other_key: {-1: 1.25}})
		refused = refused and resource.get(name) == initial
		var wrong_outer_key: Variant = "invalid" if integer_keys else 4
		resource.set(name, {update_key: {1: 2}, wrong_outer_key: {1: 3}})
		refused = refused and resource.get(name) == initial
		if not nullable:
			resource.set(name, {update_key: {1: 2}, other_key: {1: null}})
			refused = refused and resource.get(name) == initial
		var desired_group := {minimum: -1, -1: minimum, wide: initial_cell} if unsigned else {wide: minimum, wide - 1: maximum, -1: initial_cell}
		var desired := {update_key: desired_group, other_key: {}}
		var expected := desired.duplicate(true)
		resource.set(name, desired)
		var returned: Variant = resource.get(name)
		exact = exact and returned == expected and _shape(returned, outer_type, cell_type)
		if typeof(returned) != TYPE_DICTIONARY or not returned.has(update_key):
			detached = false
			continue
		desired[update_key][minimum if unsigned else wide] = 5
		returned[update_key][-1 if unsigned else wide - 1] = 6
		detached = detached and resource.get(name) == expected
		desired_values[name] = [expected, outer_type, cell_type]
	var mixed_count := 0
	for entry in resource.get_property_list():
		var name := str(entry.name)
		if not name.begins_with("group_"):
			continue
		var parts := name.split("_")
		var key: Variant = "wide" if parts[1] == "string" else -1
		var initial_cell := minimum if parts[3] == "ulong" else -maximum
		var initial := {key: {-1: initial_cell}}
		var nullable := parts[4] == "nullable"
		var cell_type := TYPE_NIL if nullable else TYPE_INT
		var outer_type := TYPE_STRING if parts[1] == "string" else TYPE_INT
		defaults = defaults and resource.get(name) == initial and _shape(resource.get(name), outer_type, cell_type)
		resource.set(name, {key: {1: 2, 0: false}})
		refused = refused and resource.get(name) == initial
		var desired := {key: {minimum: wide, -1: null if nullable else -maximum}}
		var expected := desired.duplicate(true)
		resource.set(name, desired)
		var returned: Variant = resource.get(name)
		exact = exact and returned == expected and _shape(returned, outer_type, cell_type)
		desired[key][minimum] = 17
		returned[key][-1] = 22
		detached = detached and resource.get(name) == expected
		desired_values[name] = [expected, outer_type, cell_type]
		mixed_count += 1
	var persisted := mixed_count == 14 and desired_values.size() == cases.size() + mixed_count
	var deleted := true
	for extension in ["tres", "res"]:
		var path := "user://nested-int64-storage-%d.%s" % [OS.get_process_id(), extension]
		var saved := ResourceSaver.save(resource, path) == OK
		var reloaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
		persisted = persisted and reloaded != null
		for name in desired_values:
			var expected: Array = desired_values[name]
			var value: Variant = reloaded.get(name) if reloaded else null
			persisted = persisted and value == expected[0] and _shape(value, expected[1], expected[2])
		deleted = (saved and DirAccess.remove_absolute(path) == OK) and deleted
	var cleared := true
	for name in desired_values:
		var expected: Array = desired_values[name]
		resource.set(name, {})
		var empty: Variant = resource.get(name)
		cleared = cleared and empty is Dictionary and empty.is_empty() and _shape(empty, expected[1], expected[2])
	resource = null
	var released := not is_instance_id_valid(id)
	print("NESTED_MIXED_STORAGE cases=", mixed_count)
	print("NESTED_INT64_STORAGE defaults=", defaults, " exact=", exact, " refused=", refused,
		" detached=", detached, " persisted=", persisted, " cleared=", cleared, " cleaned=", deleted and released)
	quit(0 if defaults and exact and refused and detached and persisted and cleared and deleted and released else 1)
