extends SceneTree

func _initialize() -> void:
	_probe.call_deferred()

func _typed(value: Variant) -> bool:
	return value is Array and value.get_typed_builtin() == TYPE_PACKED_VECTOR2_ARRAY

func _round_trip(resource: Resource, expected: Array, extension: String) -> bool:
	var path := "user://navigation-outlines-%d.%s" % [OS.get_process_id(), extension]
	if ResourceSaver.save(resource, path) != OK:
		return false
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var removed := DirAccess.remove_absolute(path) == OK
	if not removed or loaded == null:
		return false
	var restored: Variant = loaded.get("outlines")
	return _typed(restored) and restored == expected

func _probe() -> void:
	var script := load("res://scripts/kotlin_outline_rows.kt") as Script
	var resource := script.new() as Resource if script and script.can_instantiate() else null
	if resource == null:
		print("OUTLINE_ROWS_RESULT failures=1 cause=mount")
		quit(1)
		return
	var triangle := PackedVector2Array([Vector2.ZERO, Vector2(3.5, 0.0), Vector2(0.0, 4.25)])
	var reversed := PackedVector2Array([Vector2(0.0, 4.25), Vector2(3.5, 0.0), Vector2.ZERO])
	var expected: Array[PackedVector2Array] = [triangle, reversed, PackedVector2Array()]
	var input := expected.duplicate()
	var reflected: Variant = resource.call("echo_outlines", input)
	var exact: bool = _typed(reflected) and reflected == expected
	resource.set("outlines", reflected)
	input[0] = PackedVector2Array([Vector2(100.0, 100.0)])
	var detached: bool = reflected == expected and resource.get("outlines") == expected
	var navigation := NavigationMeshSourceGeometryData2D.new()
	resource.call("apply_outlines", navigation)
	var outlines := navigation.get_traversable_outlines()
	var consumed := _typed(outlines) and outlines == expected
	var binary := _round_trip(resource, expected, "res")
	var text := _round_trip(resource, expected, "tres")
	print("OUTLINE_ROWS_SHARED exact=", exact, " detached=", detached, " consumed=", consumed,
		" binary=", binary, " text=", text)
	var passed: bool = exact and detached and consumed and binary and text
	if not "--shared-outline-reference" in OS.get_cmdline_user_args():
		var target_lifetime: WeakRef = weakref(navigation)
		navigation = null
		passed = _check_kotlin(resource, expected, target_lifetime.get_ref() == null) and passed
	print("OUTLINE_ROWS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)

func _check_kotlin(resource: Resource, expected: Array, target_freed: bool) -> bool:
	var initial: Variant = resource.property_get_revert("outlines")
	var defaults: bool = _typed(initial) and initial.is_empty()
	var snapshot: Variant = resource.get("outlines")
	snapshot[0] = PackedVector2Array()
	var property_detached: bool = resource.get("outlines") == expected
	var too_long := PackedVector2Array()
	too_long.resize(257)
	var too_many: Array[PackedVector2Array] = []
	too_many.resize(257)
	too_many.fill(PackedVector2Array())
	var wrong_kind: Array[PackedVector3Array] = [PackedVector3Array([Vector3.ONE])]
	var malformed := [
		[expected[0], PackedVector2Array()],
		wrong_kind,
		[expected[0], PackedInt32Array([1])],
		Array([expected[0], too_long], TYPE_PACKED_VECTOR2_ARRAY, "", null),
		too_many,
	]
	var refused := true
	for bad: Array in malformed:
		refused = resource.callv("echo_outlines", [bad]) == null and refused
		resource.set("outlines", bad)
		refused = refused and resource.get("outlines") == expected
	var limit_row := PackedVector2Array()
	limit_row.resize(256)
	var limit: Array[PackedVector2Array] = []
	limit.resize(256)
	limit.fill(limit_row)
	var accepted: Variant = resource.call("echo_outlines", limit)
	var bounds: bool = _typed(accepted) and accepted == limit
	var rejected_return: bool = resource.call("oversized_outlines") == null
	var empty: Array[PackedVector2Array] = []
	resource.set("outlines", empty)
	var cleared: Variant = resource.get("outlines")
	var cleared_typed: bool = _typed(cleared) and cleared.is_empty()
	print("OUTLINE_ROWS_KOTLIN defaults=", defaults, " property_detached=", property_detached,
		" refused=", refused, " bounds=", bounds, " rejected_return=", rejected_return,
		" cleared=", cleared_typed, " target_freed=", target_freed)
	return defaults and property_detached and refused and bounds and rejected_return and cleared_typed and target_freed
