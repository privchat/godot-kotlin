extends SceneTree

const FIRST := 9007199254740993
const MIDDLE := 9007199254740997
const LAST := 9223372036854775806
const LOWEST := -9223372036854775807 - 1
const HIGHEST := 9223372036854775807

func _initialize() -> void:
	_probe.call_deferred()

func _typed(value: Variant) -> bool:
	return value is Dictionary and value.get_typed_key_builtin() == TYPE_STRING \
		and value.get_typed_value_builtin() == TYPE_PACKED_INT64_ARRAY

func _round_trip(resource: Resource, expected: Dictionary, extension: String) -> bool:
	var path := "user://named-astar-routes-%d.%s" % [OS.get_process_id(), extension]
	if ResourceSaver.save(resource, path) != OK:
		return false
	var copy := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var removed := DirAccess.remove_absolute(path) == OK
	if not removed or copy == null:
		return false
	var stored: Variant = copy.get("namedRoutes")
	return _typed(stored) and stored == expected

func _probe() -> void:
	var script := load("res://scripts/kotlin_named_astar_routes.kt") as Script
	var resource := script.new() as Resource if script and script.can_instantiate() else null
	if resource == null:
		print("NAMED_ASTAR_ROUTES_RESULT failures=1")
		quit(1)
		return
	var route := PackedInt64Array([FIRST, MIDDLE, LAST])
	var expected: Dictionary[String, PackedInt64Array] = {
		"路🎮": route,
		"signed": PackedInt64Array([LOWEST, 0, HIGHEST]),
		"missing": PackedInt64Array([FIRST, 42, LAST]),
		"repeat": PackedInt64Array([FIRST, MIDDLE, FIRST]),
		"disabled": PackedInt64Array([FIRST, LAST + 1, LAST]),
		"empty": PackedInt64Array(),
	}
	var initial: Variant = resource.get("namedRoutes")
	var defaults: bool = _typed(initial) and initial.is_empty()
	var metadata := resource.get_property_list().any(func(info: Dictionary):
		return info.name == &"namedRoutes" and info.type == TYPE_DICTIONARY and info.hint == PROPERTY_HINT_TYPE_STRING \
			and info.hint_string in ["%d:;%d:" % [TYPE_STRING, TYPE_PACKED_INT64_ARRAY],
				"%d/0:;%d/0:" % [TYPE_STRING, TYPE_PACKED_INT64_ARRAY]] \
			and (info.usage & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR))
	var input := expected.duplicate()
	var reflected: Variant = resource.call("echo_routes", input)
	var exact: bool = _typed(reflected) and reflected == expected
	resource.set("namedRoutes", reflected)
	input["路🎮"] = PackedInt64Array()
	var detached: bool = reflected == expected and resource.get("namedRoutes") == expected
	reflected["signed"] = PackedInt64Array([1])
	var copied: Variant = resource.get("namedRoutes")
	copied["路🎮"] = PackedInt64Array()
	detached = detached and resource.get("namedRoutes") == expected

	var target := AStar2D.new()
	target.add_point(FIRST, Vector2.ZERO)
	target.add_point(MIDDLE, Vector2(3, 0))
	target.add_point(LAST, Vector2(3, 4))
	target.add_point(LAST + 1, Vector2(-1, -1))
	target.set_point_disabled(LAST + 1)
	var selection_refused := true
	for name in ["unknown", "missing", "repeat", "disabled", "signed", "empty"]:
		selection_refused = selection_refused and resource.call("connect_route", target, name) == false
	selection_refused = selection_refused and target.get_point_connections(FIRST).is_empty() 		and target.get_point_connections(MIDDLE).is_empty()
	var connected: bool = resource.call("connect_route", target, "路🎮") == true 		and target.get_point_connections(FIRST) == PackedInt64Array([MIDDLE]) 		and target.get_point_connections(MIDDLE) == PackedInt64Array([LAST])
	var path: bool = connected and target.get_id_path(FIRST, LAST) == route 		and target.get_point_path(FIRST, LAST) == PackedVector2Array([Vector2.ZERO, Vector2(3, 0), Vector2(3, 4)]) 		and target.get_id_path(LAST, FIRST).is_empty()
	var signed: bool = resource.get("namedRoutes")["signed"] == PackedInt64Array([LOWEST, 0, HIGHEST])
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
	print("NAMED_ASTAR_ROUTES_SHARED defaults=", defaults, " metadata=", metadata, " exact=", exact,
		" detached=", detached, " connected=", connected, " path=", path, " selection_refused=", selection_refused,
		" signed=", signed, " binary=", binary, " text=", text, " released=", released)
	var passed: bool = defaults and metadata and exact and detached and connected and path and selection_refused \
		and signed and binary and text and released
	if not "--shared" in OS.get_cmdline_user_args():
		passed = _limits(resource, expected) and passed
	print("NAMED_ASTAR_ROUTES_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)

func _limits(resource: Resource, expected: Dictionary) -> bool:
	var full := PackedInt64Array()
	full.resize(8192)
	var last: Variant = resource.callv("echo_routes", [{"/".repeat(256): full}])
	var limits: bool = _typed(last) and last["/".repeat(256)] == full
	var too_many := {}
	for i in range(257):
		too_many[str(i)] = PackedInt64Array()
	var malformed := [
		{&"indices": full}, {"indices": PackedInt32Array([1])}, {"indices": [2]},
		{"indices": null}, {"bound": full, "extra": PackedInt64Array([1])}, too_many,
		{"🎮".repeat(257): PackedInt64Array()},
	]
	var refused := true
	for invalid: Dictionary in malformed:
		refused = resource.callv("echo_routes", [invalid]) == null and refused
		resource.set("namedRoutes", invalid)
		refused = refused and resource.get("namedRoutes") == expected
	var oversized_return_refused: bool = resource.call("oversized_routes") == null
	var reverted: Variant = resource.property_get_revert("namedRoutes")
	var typed_revert: bool = _typed(reverted) and reverted.is_empty()
	resource.set("namedRoutes", {})
	var stored: Variant = resource.get("namedRoutes")
	var cleared: bool = _typed(stored) and stored.is_empty()
	print("NAMED_ASTAR_ROUTES_KOTLIN limits=", limits, " refused=", refused, " oversized_return_refused=", oversized_return_refused,
		" reverted=", typed_revert, " cleared=", cleared)
	return limits and refused and oversized_return_refused and typed_revert and cleared
