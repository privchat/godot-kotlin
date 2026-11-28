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
	passed = _check_named_routes(resource) and passed
	passed = _check_named_palettes(resource) and passed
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


func _typed_routes(value: Variant) -> bool:
	return value is Dictionary and value.get_typed_key_builtin() == TYPE_STRING \
		and value.get_typed_value_builtin() == TYPE_PACKED_VECTOR3_ARRAY

func _routes_round_trip(resource: Resource, expected: Dictionary, extension: String) -> bool:
	var path := "user://named-curve-%d.%s" % [OS.get_process_id(), extension]
	if ResourceSaver.save(resource, path) != OK:
		return false
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var removed := DirAccess.remove_absolute(path) == OK
	if not removed or loaded == null:
		return false
	var stored: Variant = loaded.get("namedRoutes")
	return _typed_routes(stored) and stored == expected

func _check_named_routes(resource: Resource) -> bool:
	var path := PackedVector3Array([Vector3.ZERO, Vector3(3, 4, 0), Vector3(3, 4, 12)])
	var expected: Dictionary[String, PackedVector3Array] = {
		"楼🎮": path, "alternate": PackedVector3Array([Vector3(-2.5, 4.25, -0.5)]), "empty": PackedVector3Array(),
	}
	var input := expected.duplicate()
	var reflected: Variant = resource.call("echo_routes", input)
	var exact: bool = _typed_routes(reflected) and reflected == expected
	resource.set("namedRoutes", reflected)
	input["楼🎮"] = PackedVector3Array()
	var detached: bool = reflected == expected and resource.get("namedRoutes") == expected
	if reflected is Dictionary:
		reflected["alternate"] = PackedVector3Array([Vector3.ONE])
		detached = detached and resource.get("namedRoutes") == expected
	var target := Curve3D.new()
	target.add_point(Vector3(-1, -1, -1))
	var applied: bool = resource.call("apply_route", target, "楼🎮") == true
	var consumed: bool = applied and target.point_count == path.size()
	for index in range(path.size()):
		consumed = consumed and target.get_point_position(index) == path[index]
	var length := target.get_baked_length()
	var baked: bool = consumed and absf(length - 17.0) < 0.25
	var refused: bool = resource.call("apply_route", target, "missing") == false \
		and target.point_count == path.size() and target.get_point_position(2) == path[2] and target.get_baked_length() == length
	var cleared: bool = resource.call("apply_route", target, "empty") == true and target.point_count == 0
	var binary := _routes_round_trip(resource, expected, "res")
	var text := _routes_round_trip(resource, expected, "tres")
	print("PACKED_VECTOR3_MAP_SHARED exact=", exact, " detached=", detached, " consumed=", consumed,
		" baked=", baked, " refused=", refused, " cleared=", cleared, " binary=", binary, " text=", text)
	var passed: bool = exact and detached and consumed and baked and refused and cleared and binary and text
	if not "--shared-outline-reference" in OS.get_cmdline_user_args():
		passed = _check_route_limits(resource, expected) and passed
	return passed

func _check_route_limits(resource: Resource, expected: Dictionary) -> bool:
	var edge := PackedVector3Array()
	edge.resize(4096)
	var boundary: Variant = resource.call("echo_routes", {"bound": edge})
	var at_limit: bool = _typed_routes(boundary) and boundary["bound"] == edge
	var over := {"bound": edge, "extra": PackedVector3Array([Vector3.ZERO])}
	var over_keys := {}
	for index in range(257):
		over_keys[str(index)] = PackedVector3Array()
	var malformed := [
		{&"route": edge}, {"route": PackedVector2Array([Vector2.ZERO])}, {"route": [Vector3.ZERO]}, {"route": null},
		{"route": PackedVector3Array([Vector3(INF, 0, 0)])}, over, over_keys,
	]
	var refused := true
	for bad: Dictionary in malformed:
		refused = resource.callv("echo_routes", [bad]) == null and refused
		resource.set("namedRoutes", bad)
		refused = refused and resource.get("namedRoutes") == expected
	var overflow_refused: bool = resource.call("overflowing_routes") == null
	var defaults: Variant = resource.property_get_revert("namedRoutes")
	var typed_defaults: bool = _typed_routes(defaults) and defaults.is_empty()
	resource.set("namedRoutes", {})
	var stored: Variant = resource.get("namedRoutes")
	var cleared: bool = _typed_routes(stored) and stored.is_empty()
	print("PACKED_VECTOR3_MAP_KOTLIN limits=", at_limit, " refused=", refused, " overflow_refused=", overflow_refused,
		" defaults=", typed_defaults, " cleared=", cleared)
	return at_limit and refused and overflow_refused and typed_defaults and cleared


func _typed_palettes(value: Variant) -> bool:
	return value is Dictionary and value.get_typed_key_builtin() == TYPE_STRING \
		and value.get_typed_value_builtin() == TYPE_PACKED_COLOR_ARRAY


func _palette_round_trip(resource: Resource, expected: Dictionary, extension: String) -> bool:
	var path := "user://named-gradient-%d.%s" % [OS.get_process_id(), extension]
	if ResourceSaver.save(resource, path) != OK:
		return false
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var removed := DirAccess.remove_absolute(path) == OK
	if not removed or loaded == null:
		return false
	var stored: Variant = loaded.get("namedPalettes")
	return _typed_palettes(stored) and stored == expected


func _check_named_palettes(resource: Resource) -> bool:
	var palette := PackedColorArray([Color(2, 0, 0.25, 0.5), Color(0, 1, 0.75, 1)])
	var expected: Dictionary[String, PackedColorArray] = {
		"黄昏🎨": palette, "single": PackedColorArray([Color.BLUE]), "empty": PackedColorArray(),
		"wrong-count": PackedColorArray([Color.RED, Color.GREEN, Color.BLUE]),
	}
	var input := expected.duplicate()
	var reflected: Variant = resource.call("echo_palettes", input)
	var exact: bool = _typed_palettes(reflected) and reflected == expected
	resource.set("namedPalettes", reflected)
	input["黄昏🎨"] = PackedColorArray()
	var detached: bool = reflected == expected and resource.get("namedPalettes") == expected
	if reflected is Dictionary:
		reflected["single"] = PackedColorArray()
		detached = detached and resource.get("namedPalettes") == expected
	var target := Gradient.new()
	target.offsets = PackedFloat32Array([0.25, 0.75])
	var notifications := [0]
	target.changed.connect(func(): notifications[0] += 1)
	var applied: bool = resource.call("apply_palette", target, "黄昏🎨") == true
	var offsets := PackedFloat32Array([0.25, 0.75])
	var consumed: bool = applied and target.colors == palette and target.offsets == offsets and notifications[0] == 1
	var sampled: bool = target.sample(0.5).is_equal_approx(Color(1, 0.5, 0.5, 0.75))
	var refused := true
	for invalid in ["missing", "single", "empty", "wrong-count"]:
		refused = resource.call("apply_palette", target, invalid) == false and refused
	refused = refused and target.colors == palette and target.offsets == offsets and notifications[0] == 1
	var binary := _palette_round_trip(resource, expected, "res")
	var text := _palette_round_trip(resource, expected, "tres")
	print("PACKED_COLOR_MAP_SHARED exact=", exact, " detached=", detached, " consumed=", consumed,
		" sampled=", sampled, " refused=", refused, " binary=", binary, " text=", text)
	var passed: bool = exact and detached and consumed and sampled and refused and binary and text
	if not "--shared-outline-reference" in OS.get_cmdline_user_args():
		passed = _check_palette_limits(resource, expected) and passed
	return passed


func _check_palette_limits(resource: Resource, expected: Dictionary) -> bool:
	var edge := PackedColorArray()
	edge.resize(4096)
	var boundary: Variant = resource.call("echo_palettes", {"bound": edge})
	var at_limit: bool = _typed_palettes(boundary) and boundary["bound"] == edge
	var over := {"bound": edge, "extra": PackedColorArray([Color.WHITE])}
	var over_keys := {}
	for index in range(257):
		over_keys[str(index)] = PackedColorArray()
	var malformed := [
		{&"palette": edge}, {"palette": [Color.WHITE]}, {"palette": PackedVector3Array([Vector3.ZERO])},
		{"palette": PackedColorArray([Color(1, 1, 1, INF)])}, over, over_keys,
	]
	var refused := true
	for bad: Dictionary in malformed:
		refused = resource.callv("echo_palettes", [bad]) == null and refused
		resource.set("namedPalettes", bad)
		refused = refused and resource.get("namedPalettes") == expected
	var overflow_refused: bool = resource.call("overflowing_palettes") == null
	var defaults: Variant = resource.property_get_revert("namedPalettes")
	var typed_defaults: bool = _typed_palettes(defaults) and defaults.is_empty()
	resource.set("namedPalettes", {})
	var stored: Variant = resource.get("namedPalettes")
	var cleared: bool = _typed_palettes(stored) and stored.is_empty()
	print("PACKED_COLOR_MAP_KOTLIN limits=", at_limit, " refused=", refused, " overflow_refused=", overflow_refused,
		" defaults=", typed_defaults, " cleared=", cleared)
	return at_limit and refused and overflow_refused and typed_defaults and cleared
