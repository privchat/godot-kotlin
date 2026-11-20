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
		var original_key: Variant = wide if integer_keys else "wide"
		var other_key: Variant = 0 if integer_keys else "empty"
		var update_key: Variant = wide - 1 if integer_keys else "名字🎮"
		var cell_type := TYPE_NIL if nullable else TYPE_INT
		var outer_type := TYPE_INT if integer_keys else TYPE_STRING
		var initial: Variant = resource.get(name)
		var initial_cell: Variant = null if nullable else 0
		defaults = (defaults and initial == {original_key: {wide: -maximum, -7: initial_cell}, other_key: {}}
			and _shape(initial, outer_type, cell_type))
		resource.set(name, {update_key: {1: 2}, other_key: {-1: 1.25}})
		refused = refused and resource.get(name) == initial
		var wrong_outer_key: Variant = "invalid" if integer_keys else 4
		resource.set(name, {update_key: {1: 2}, wrong_outer_key: {1: 3}})
		refused = refused and resource.get(name) == initial
		if not nullable:
			resource.set(name, {update_key: {1: 2}, other_key: {1: null}})
			refused = refused and resource.get(name) == initial
		var desired := {update_key: {wide: minimum, wide - 1: maximum, -1: initial_cell}, other_key: {}}
		var expected := desired.duplicate(true)
		resource.set(name, desired)
		var returned: Variant = resource.get(name)
		exact = exact and returned == expected and _shape(returned, outer_type, cell_type)
		if typeof(returned) != TYPE_DICTIONARY or not returned.has(update_key):
			detached = false
			continue
		desired[update_key][wide] = 5
		returned[update_key][wide - 1] = 6
		detached = detached and resource.get(name) == expected
		desired_values[name] = [expected, outer_type, cell_type]
	var path := "user://nested-int64-storage-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var reloaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted := reloaded != null and desired_values.size() == cases.size()
	var cleared := true
	for name in desired_values:
		var expected: Array = desired_values[name]
		var persisted_value: Variant = reloaded.get(name) if reloaded else null
		persisted = persisted and persisted_value == expected[0] and _shape(persisted_value, expected[1], expected[2])
		resource.set(name, {})
		var empty: Variant = resource.get(name)
		cleared = cleared and empty is Dictionary and empty.is_empty() and _shape(empty, expected[1], expected[2])
	var deleted := saved and DirAccess.remove_absolute(path) == OK
	resource = null
	reloaded = null
	var released := not is_instance_id_valid(id)
	print("NESTED_INT64_STORAGE defaults=", defaults, " exact=", exact, " refused=", refused,
		" detached=", detached, " persisted=", persisted, " cleared=", cleared, " cleaned=", deleted and released)
	quit(0 if defaults and exact and refused and detached and persisted and cleared and deleted and released else 1)
