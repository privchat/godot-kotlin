extends SceneTree

const SOURCE := "res://scripts/kotlin_path_keyed_packed_polygons.kt"
const LEFT := ^"左/轮廓🎮"
const RIGHT := ^"右/轮廓🎮"
const WRONG := ^"Other"
const ABSOLUTE := ^"/root/场景/轮廓"
const SUBNAMES := ^"左/轮廓🎮:material:shader_parameter"
const OUTLINES := &"outlines"
const COLORS := &"vertexColors"


func _initialize() -> void:
	_probe.call_deferred()


func _map(kind: int, data: Dictionary) -> Dictionary:
	return Dictionary(data, TYPE_NODE_PATH, "", null, kind, "", null)


func _matches(value: Variant, kind: int, expected: Dictionary) -> bool:
	if not value is Dictionary or value.get_typed_key_builtin() != TYPE_NODE_PATH \
			or value.get_typed_value_builtin() != kind or value.size() != expected.size():
		return false
	for key in value:
		if typeof(key) != TYPE_NODE_PATH or not expected.has(key) or typeof(value[key]) != kind \
				or value[key] != expected[key]:
			return false
	return true


func _roundtrip(resource: Resource, samples: Dictionary, expected: Dictionary, format: String) -> bool:
	var path := "res://path-keyed-packed-polygons-%s.%s" % [OS.get_process_id(), format]
	if ResourceSaver.save(resource, path) != OK:
		return false
	var restored := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var removed := DirAccess.remove_absolute(path) == OK
	if restored == null or not removed:
		return false
	for property in samples:
		if not _matches(restored.get(property), samples[property][0], expected[property]):
			return false
	return true


func _samples() -> Dictionary:
	return {
		OUTLINES: [TYPE_PACKED_VECTOR2_ARRAY, PackedVector2Array(),
			PackedVector2Array([Vector2(0, 0), Vector2(2, 0), Vector2(0, 2)]),
			PackedVector2Array([Vector2(0, 0), Vector2(4, 0), Vector2(0, 4)]),
			PackedVector2Array([Vector2(INF, 0)])],
		COLORS: [TYPE_PACKED_COLOR_ARRAY, PackedColorArray(),
			PackedColorArray([Color(2.0, 0.25, 0.5), Color.GREEN, Color.BLUE]),
			PackedColorArray([Color(0.125, 0.25, 0.5), Color.WHITE, Color.BLACK]),
			PackedColorArray([Color(INF, 0, 0)])],
	}


func _polygon(parent: Node, name: String) -> Polygon2D:
	var branch := Node2D.new()
	branch.name = name
	parent.add_child(branch)
	var result := Polygon2D.new()
	result.name = "轮廓🎮"
	branch.add_child(result)
	return result


func _native_matches(left: Polygon2D, right: Polygon2D, expected: Dictionary) -> bool:
	return left.get_polygon() == expected[OUTLINES][LEFT] and right.get_polygon() == expected[OUTLINES][RIGHT] \
		and left.get_vertex_colors() == expected[COLORS][LEFT] and right.get_vertex_colors() == expected[COLORS][RIGHT]


func _apply_refused(resource: Resource, scene_root: Node, left: Polygon2D, right: Polygon2D,
		samples: Dictionary, original: Dictionary) -> bool:
	var good: Variant = samples[OUTLINES][2]
	var changed: Variant = samples[OUTLINES][3]
	var colors: Variant = samples[COLORS][2]
	var bad: Array = [
		[{LEFT: changed, WRONG: good}, {LEFT: colors, WRONG: colors}],
		[{LEFT: changed, SUBNAMES: good}, {LEFT: colors, SUBNAMES: colors}],
		[{LEFT: changed, RIGHT: good}, {LEFT: colors}],
		[{LEFT: changed, RIGHT: good}, {LEFT: colors, RIGHT: PackedColorArray([Color.RED])}],
	]
	for pair in bad:
		resource.set(OUTLINES, _map(TYPE_PACKED_VECTOR2_ARRAY, pair[0]))
		resource.set(COLORS, _map(TYPE_PACKED_COLOR_ARRAY, pair[1]))
		if resource.call("apply_polygons", scene_root) != false or not _native_matches(left, right, original):
			return false
	return true


func _rejects_invalid(resource: Resource, samples: Dictionary, expected: Dictionary) -> bool:
	var valid := true
	for property in samples:
		var row: Array = samples[property]
		var kind: int = row[0]
		var too_many := {}
		for index in 257:
			too_many[NodePath(str(index))] = row[1]
		var limit: Variant = row[1].duplicate()
		limit.resize(4096)
		for invalid in [
			null, {str(LEFT): row[2]}, {StringName(str(LEFT)): row[2]}, {LEFT: row[2], RIGHT: null},
			{LEFT: row[2], RIGHT: PackedFloat32Array([1.0])}, {LEFT: row[2], RIGHT: row[4]},
			too_many, {NodePath("🎮".repeat(257)): row[2]}, {LEFT: limit, RIGHT: row[2]},
			Dictionary({}, TYPE_STRING, "", null, kind, "", null), _map(TYPE_ARRAY, {}),
		]:
			resource.set(property, invalid)
			valid = _matches(resource.get(property), kind, expected[property]) and valid
		var at_limit := {NodePath("🎮".repeat(256)): limit}
		valid = _matches(resource.call("echo_" + str(property), at_limit), kind, at_limit) and valid
	return valid and NodePath("Left/Shape") == NodePath("Left//Shape") \
		and resource.call("normalized_collision") == null


func _collect_wrappers() -> void:
	var path := "res://scripts/BuildProfileLifetime.cs"
	if ResourceLoader.exists(path):
		var helper := Node.new()
		helper.set_script(load(path))
		for _frame in 3:
			helper.call("CollectWrappers")
			await process_frame
		helper.free()
	await process_frame


func _probe() -> void:
	var script := load(SOURCE) as Script
	var resource := script.new() as Resource if script and script.can_instantiate() else null
	if resource == null:
		print("PATH_KEYED_PACKED_POLYGONS_RESULT failures=1")
		quit(1)
		return
	var samples := _samples()
	var defaults := true
	var methods := true
	var detached := true
	var replaced := true
	var expected := {}
	for property in samples:
		var row: Array = samples[property]
		var kind: int = row[0]
		var initial := {LEFT: row[2], ^"obsolete": row[1]}
		var input := _map(kind, initial)
		defaults = _matches(resource.get(property), kind, {}) and defaults
		methods = _matches(resource.call("echo_" + str(property), input), kind, initial) and methods
		resource.set(property, input)
		input[LEFT] = row[1]
		var output: Dictionary = resource.get(property)
		output[LEFT] = row[1]
		detached = _matches(resource.get(property), kind, initial) and detached
		expected[property] = {LEFT: row[2], RIGHT: row[3]}
		resource.set(property, _map(kind, expected[property]))
		replaced = _matches(resource.get(property), kind, expected[property]) and replaced

	var scene_root := Node2D.new()
	root.add_child(scene_root)
	var left := _polygon(scene_root, "左")
	var right := _polygon(scene_root, "右")
	var other := Node.new()
	other.name = "Other"
	scene_root.add_child(other)
	var applied: bool = resource.call("apply_polygons", scene_root) == true and _native_matches(left, right, expected)
	var refused := _apply_refused(resource, scene_root, left, right, samples, expected)
	var path_types := true
	for property in samples:
		var row: Array = samples[property]
		expected[property][ABSOLUTE] = row[1]
		expected[property][SUBNAMES] = row[2]
		expected[property][NodePath()] = row[1]
		resource.set(property, _map(row[0], expected[property]))
		path_types = _matches(resource.get(property), row[0], expected[property]) and path_types
	path_types = path_types and ABSOLUTE.is_absolute() and SUBNAMES.get_subname_count() == 2

	var text := _roundtrip(resource, samples, expected, "tres")
	var binary := _roundtrip(resource, samples, expected, "res")
	var strict := true
	if not OS.get_cmdline_user_args().has("--shared"):
		strict = _rejects_invalid(resource, samples, expected)
		print("PATH_KEYED_PACKED_POLYGONS_KOTLIN malformed_atomic=", strict)
	var cleared := true
	for property in samples:
		expected[property] = {}
		resource.set(property, _map(samples[property][0], {}))
		cleared = _matches(resource.get(property), samples[property][0], {}) and cleared
	cleared = _roundtrip(resource, samples, expected, "res") and cleared

	var refs := [weakref(resource), weakref(scene_root), weakref(left), weakref(right), weakref(other)]
	resource = null
	scene_root.free()
	await _collect_wrappers()
	var cleanup := refs.all(func(ref: WeakRef): return ref.get_ref() == null)
	var passed := defaults and methods and detached and replaced and applied and refused and path_types \
		and text and binary and strict and cleared and cleanup
	print("PATH_KEYED_PACKED_POLYGONS_SHARED defaults=", defaults, " methods=", methods,
		" detached=", detached, " replaced=", replaced, " applied=", applied, " refused=", refused,
		" path_types=", path_types, " text=", text, " binary=", binary, " cleared=", cleared, " cleanup=", cleanup)
	print("PATH_KEYED_PACKED_POLYGONS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
