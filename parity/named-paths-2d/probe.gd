extends SceneTree

func _initialize() -> void:
	_probe.call_deferred()

func _typed(value: Variant) -> bool:
	return value is Dictionary and value.get_typed_key_builtin() == TYPE_STRING \
		and value.get_typed_value_builtin() == TYPE_PACKED_VECTOR2_ARRAY

func _round_trip(resource: Resource, expected: Dictionary, extension: String) -> bool:
	var path := "user://named-paths-2d-%d.%s" % [OS.get_process_id(), extension]
	if ResourceSaver.save(resource, path) != OK:
		return false
	var copy := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var removed := DirAccess.remove_absolute(path) == OK
	if not removed or copy == null:
		return false
	var stored: Variant = copy.get("namedPaths")
	return _typed(stored) and stored == expected

func _geometry_widths(resource: Resource, shared: bool) -> bool:
	var scalar_curve := Curve.new()
	var path2d := Curve2D.new()
	var path3d := Curve3D.new()
	var line := Line2D.new()
	var polygon := Polygon2D.new()
	polygon.polygon = PackedVector2Array([Vector2.ZERO, Vector2.RIGHT, Vector2.ONE, Vector2(0.5, 0.5)])
	var geometry: int = resource.call("edit_geometry", scalar_curve, path2d, path3d, line, polygon)
	var refused := true
	if not shared:
		refused = resource.call("refuses_geometry", scalar_curve, path2d, path3d, line, polygon) == true
		print("GEOMETRY_WIDTHS_KOTLIN refused_without_mutation=", refused)
	line.free()
	polygon.free()
	print("GEOMETRY_WIDTHS_SHARED scalar=", (geometry & 1) != 0, " path2d=", (geometry & 2) != 0,
		" path3d=", (geometry & 4) != 0, " line=", (geometry & 8) != 0, " polygon=", (geometry & 16) != 0)
	return geometry == 31 and refused

func _probe() -> void:
	var script := load("res://scripts/kotlin_named_paths_2d.kt") as Script
	var resource := script.new() as Resource if script and script.can_instantiate() else null
	if resource == null:
		print("NAMED_2D_PATHS_RESULT failures=1")
		quit(1)
		return
	var path := PackedVector2Array([Vector2.ZERO, Vector2(3, 4), Vector2(3, 9)])
	var expected: Dictionary[String, PackedVector2Array] = {
		"楼🎮": path, "alternate": PackedVector2Array([Vector2(-2.5, 4.25)]), "empty": PackedVector2Array(),
	}
	var initial: Variant = resource.get("namedPaths")
	var defaults: bool = _typed(initial) and initial.is_empty()
	var metadata := resource.get_property_list().any(func(info: Dictionary):
		return info.name == &"namedPaths" and info.type == TYPE_DICTIONARY and info.hint == PROPERTY_HINT_TYPE_STRING \
			and info.hint_string in ["%d:;%d:" % [TYPE_STRING, TYPE_PACKED_VECTOR2_ARRAY],
				"%d/0:;%d/0:" % [TYPE_STRING, TYPE_PACKED_VECTOR2_ARRAY]] \
			and (info.usage & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR))
	var input := expected.duplicate()
	var reflected: Variant = resource.call("echo_paths", input)
	var exact: bool = _typed(reflected) and reflected == expected
	resource.set("namedPaths", reflected)
	input["楼🎮"] = PackedVector2Array()
	var detached: bool = reflected == expected and resource.get("namedPaths") == expected
	reflected["alternate"] = PackedVector2Array([Vector2.ONE])
	var copied: Variant = resource.get("namedPaths")
	copied["楼🎮"] = PackedVector2Array()
	detached = detached and resource.get("namedPaths") == expected

	var target := Curve2D.new()
	target.add_point(Vector2(-1, -1))
	var applied: bool = resource.call("apply_path", target, "楼🎮") == true
	var consumed: bool = applied and target.point_count == path.size()
	for index in range(path.size()):
		consumed = consumed and target.get_point_position(index) == path[index]
	var length := target.get_baked_length()
	var baked := consumed and absf(length - 10.0) < 0.25 \
		and target.sample_baked(10).distance_to(path[2]) < 0.25
	var selection_refused: bool = resource.call("apply_path", target, "missing") == false \
		and target.point_count == path.size() and target.get_point_position(2) == path[2] and target.get_baked_length() == length
	var cleared: bool = resource.call("apply_path", target, "empty") == true and target.point_count == 0
	var binary := _round_trip(resource, expected, "res")
	var text := _round_trip(resource, expected, "tres")
	var weak: WeakRef = weakref(target)
	target = null
	if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
		var gc := Node.new()
		gc.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _frame in range(3):
			gc.call("CollectWrappers")
			await process_frame
		gc.free()
	await process_frame
	var released := weak.get_ref() == null
	print("NAMED_2D_PATHS_SHARED defaults=", defaults, " metadata=", metadata, " exact=", exact,
		" detached=", detached, " consumed=", consumed, " baked=", baked, " selection_refused=", selection_refused,
		" cleared=", cleared, " binary=", binary, " text=", text, " released=", released)
	var passed: bool = defaults and metadata and exact and detached and consumed and baked and selection_refused \
		and cleared and binary and text and released
	var shared := "--shared" in OS.get_cmdline_user_args()
	passed = _geometry_widths(resource, shared) and passed
	if not shared:
		passed = _limits(resource, expected) and passed
	print("NAMED_2D_PATHS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)

func _limits(resource: Resource, expected: Dictionary) -> bool:
	var full := PackedVector2Array()
	full.resize(4096)
	var last: Variant = resource.callv("echo_paths", [{"/".repeat(256): full}])
	var limits: bool = _typed(last) and last["/".repeat(256)] == full
	var too_many := {}
	for i in range(257):
		too_many[str(i)] = PackedVector2Array()
	var malformed := [
		{&"route": full}, {"route": PackedVector3Array([Vector3.ZERO])}, {"route": [Vector2.ZERO]},
		{"route": null}, {"route": PackedVector2Array([Vector2(INF, 0)])},
		{"bound": full, "extra": PackedVector2Array([Vector2.ZERO])}, too_many,
		{"🎮".repeat(257): PackedVector2Array()},
	]
	var refused := true
	for invalid: Dictionary in malformed:
		refused = resource.callv("echo_paths", [invalid]) == null and refused
		resource.set("namedPaths", invalid)
		refused = refused and resource.get("namedPaths") == expected
	var overflow_refused: bool = resource.call("overflowing_paths") == null
	var reverted: Variant = resource.property_get_revert("namedPaths")
	var typed_revert: bool = _typed(reverted) and reverted.is_empty()
	resource.set("namedPaths", {})
	var stored: Variant = resource.get("namedPaths")
	var cleared: bool = _typed(stored) and stored.is_empty()
	print("NAMED_2D_PATHS_KOTLIN limits=", limits, " refused=", refused, " overflow_refused=", overflow_refused,
		" reverted=", typed_revert, " cleared=", cleared)
	return limits and refused and overflow_refused and typed_revert and cleared
