extends SceneTree

const SOURCE := "res://scripts/kotlin_path_keyed_navigation_tiles.kt"
const TILE := ^"Tiles/北🎮"
const EMPTY := ^"Tiles/Empty"
const WRONG := ^"Tiles/Other"
const VERTICES := &"tileVertices"
const POLYGONS := &"tilePolygons"


func _initialize() -> void:
	_probe.call_deferred()


func _vertices(size: float) -> PackedVector3Array:
	return PackedVector3Array([Vector3.ZERO, Vector3(0, 0, size), Vector3(size, 0, size), Vector3(size, 0, 0)])


func _faces() -> Array[PackedInt32Array]:
	return [PackedInt32Array([0, 1, 2]), PackedInt32Array([0, 2, 3])]


func _kind(property: StringName) -> int:
	return TYPE_PACKED_VECTOR3_ARRAY if property == VERTICES else TYPE_ARRAY


func _map(property: StringName, values: Dictionary) -> Dictionary:
	return Dictionary(values, TYPE_NODE_PATH, "", null, _kind(property), "", null)


func _matches(value: Variant, property: StringName, expected: Dictionary) -> bool:
	if not value is Dictionary or value.get_typed_key_builtin() != TYPE_NODE_PATH \
			or value.get_typed_value_builtin() != _kind(property) or value.size() != expected.size():
		return false
	for key in value:
		if typeof(key) != TYPE_NODE_PATH or not expected.has(key) or typeof(value[key]) != _kind(property) \
				or value[key] != expected[key]:
			return false
		if property == POLYGONS and value[key].get_typed_builtin() != TYPE_PACKED_INT32_ARRAY:
			return false
	return true


func _roundtrip(resource: Resource, expected: Dictionary, format: String) -> bool:
	var path := "res://path-keyed-navigation-tiles-%s.%s" % [OS.get_process_id(), format]
	if ResourceSaver.save(resource, path) != OK:
		return false
	var restored := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var removed := DirAccess.remove_absolute(path) == OK
	if restored == null or not removed:
		return false
	for property in [VERTICES, POLYGONS]:
		if not _matches(restored.get(property), property, expected[property]):
			return false
	return true


func _mesh_matches(mesh: NavigationMesh, points: PackedVector3Array, faces: Array[PackedInt32Array]) -> bool:
	if mesh == null or mesh.get_vertices() != points or mesh.get_polygon_count() != faces.size():
		return false
	for index in faces.size():
		if mesh.get_polygon(index) != faces[index]:
			return false
	return true


func _queried(region: NavigationRegion3D, point: Vector3) -> bool:
	for _frame in 30:
		await physics_frame
		if NavigationServer3D.region_get_closest_point(region.get_rid(), point + Vector3(0, 2, 0)).is_equal_approx(point):
			return true
	return false


func _reject_application(resource: Resource, scene: Node, region: NavigationRegion3D, expected: Dictionary) -> bool:
	var live_id := region.navigation_mesh.get_instance_id()
	for row in [PackedInt32Array([0, 1]), PackedInt32Array([0, 1, 1]), PackedInt32Array([0, 1, 4]),
			PackedInt32Array([-1, 1, 2])]:
		var malformed: Array[PackedInt32Array] = [PackedInt32Array([0, 1, 2]), row]
		resource.set(POLYGONS, _map(POLYGONS, {TILE: malformed}))
		if resource.call("apply_tile", scene, TILE) != false or region.navigation_mesh.get_instance_id() != live_id:
			return false
	resource.set(POLYGONS, _map(POLYGONS, expected[POLYGONS]))
	return resource.call("apply_tile", scene, ^"Tiles/Missing") == false \
		and resource.call("apply_tile", scene, WRONG) == false \
		and resource.call("apply_tile", scene, ^"Tiles/北🎮:navigation_mesh") == false \
		and region.navigation_mesh.get_instance_id() == live_id \
		and _mesh_matches(region.navigation_mesh, expected[VERTICES][TILE], expected[POLYGONS][TILE])


func _reject_containers(resource: Resource, expected: Dictionary) -> bool:
	var valid := true
	var wrong_empty: Array[PackedInt64Array] = []
	var at_limit: Array[PackedInt32Array] = []
	for _index in 256:
		at_limit.append(PackedInt32Array())
	var one_more: Array[PackedInt32Array] = [PackedInt32Array()]
	var full_indices := PackedInt32Array()
	full_indices.resize(4096)
	var full_indices_row: Array[PackedInt32Array] = [full_indices]
	var extra_indices_row: Array[PackedInt32Array] = [PackedInt32Array([0])]
	for invalid in [
		null, {str(TILE): _faces()}, {TILE: _faces(), EMPTY: null}, {TILE: _faces(), EMPTY: wrong_empty},
		{TILE: _faces(), EMPTY: [PackedInt64Array([1, 2, 3])]}, {TILE: at_limit, EMPTY: one_more},
		{TILE: full_indices_row, EMPTY: extra_indices_row},
		Dictionary({}, TYPE_NODE_PATH, "", null, TYPE_PACKED_INT32_ARRAY, "", null),
	]:
		resource.set(POLYGONS, invalid)
		valid = _matches(resource.get(POLYGONS), POLYGONS, expected[POLYGONS]) and valid
	for invalid in [
		null, {str(TILE): _vertices(4)}, {TILE: _vertices(4), EMPTY: [Vector3.ZERO]},
		{TILE: _vertices(4), EMPTY: PackedVector3Array([Vector3(INF, 0, 0)])},
		Dictionary({}, TYPE_STRING_NAME, "", null, TYPE_PACKED_VECTOR3_ARRAY, "", null),
	]:
		resource.set(VERTICES, invalid)
		valid = _matches(resource.get(VERTICES), VERTICES, expected[VERTICES]) and valid
	var extremes: Array[PackedInt32Array] = [PackedInt32Array([-2147483648, 0, 2147483647])]
	var untyped := {TILE: extremes, EMPTY: []}
	var empty: Array[PackedInt32Array] = []
	return valid and _matches(resource.call("echo_tilePolygons", untyped), POLYGONS, {TILE: extremes, EMPTY: empty}) \
		and _matches(resource.call("echo_tilePolygons", {TILE: at_limit}), POLYGONS, {TILE: at_limit}) \
		and _matches(resource.call("echo_tilePolygons", {TILE: full_indices_row}), POLYGONS, {TILE: full_indices_row}) \
		and resource.call("invalid_faces") == null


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
		print("PATH_KEYED_NAVIGATION_TILES_RESULT failures=1")
		quit(1)
		return
	var empty_faces: Array[PackedInt32Array] = []
	var initial := {VERTICES: {TILE: _vertices(4), EMPTY: PackedVector3Array()},
		POLYGONS: {TILE: _faces(), EMPTY: empty_faces}}
	var defaults := true
	var methods := true
	var detached := true
	for property in [VERTICES, POLYGONS]:
		var input := _map(property, initial[property].duplicate(true))
		defaults = _matches(resource.get(property), property, {}) and defaults
		methods = _matches(resource.call("echo_" + str(property), input), property, initial[property]) and methods
		resource.set(property, input)
		var output: Dictionary = resource.get(property)
		if property == POLYGONS:
			input[TILE].clear()
			output[TILE].clear()
		else:
			input[TILE] = PackedVector3Array()
			output[TILE] = PackedVector3Array()
		detached = _matches(resource.get(property), property, initial[property]) and detached

	var scene := Node3D.new()
	var branch := Node3D.new()
	branch.name = "Tiles"
	scene.add_child(branch)
	var region := NavigationRegion3D.new()
	region.name = "北🎮"
	branch.add_child(region)
	var other := Node3D.new()
	other.name = "Other"
	branch.add_child(other)
	root.add_child(scene)
	var applied: bool = resource.call("apply_tile", scene, TILE) == true \
		and _mesh_matches(region.navigation_mesh, initial[VERTICES][TILE], initial[POLYGONS][TILE])
	var queried: bool = await _queried(region, Vector3(1, 0, 1))
	var prior: WeakRef = weakref(region.navigation_mesh)
	var expected := {VERTICES: {TILE: _vertices(8), EMPTY: PackedVector3Array()},
		POLYGONS: {TILE: _faces(), EMPTY: empty_faces}}
	resource.set(VERTICES, _map(VERTICES, expected[VERTICES]))
	resource.set(POLYGONS, _map(POLYGONS, expected[POLYGONS]))
	var replaced: bool = resource.call("apply_tile", scene, TILE) == true \
		and _mesh_matches(region.navigation_mesh, expected[VERTICES][TILE], expected[POLYGONS][TILE])
	queried = (await _queried(region, Vector3(6, 0, 1))) and queried
	await _collect_wrappers()
	replaced = replaced and prior.get_ref() == null
	var refused := _reject_application(resource, scene, region, expected)

	var text := _roundtrip(resource, expected, "tres")
	var binary := _roundtrip(resource, expected, "res")
	var strict := true
	if not OS.get_cmdline_user_args().has("--shared"):
		strict = _reject_containers(resource, expected)
		print("PATH_KEYED_NAVIGATION_TILES_KOTLIN malformed_atomic=", strict)

	var cleared := true
	for property in [VERTICES, POLYGONS]:
		resource.set(property, _map(property, {}))
		cleared = _matches(resource.get(property), property, {}) and cleared
	cleared = _roundtrip(resource, {VERTICES: {}, POLYGONS: {}}, "res") and cleared
	var refs := [weakref(resource), weakref(scene), weakref(region), weakref(region.navigation_mesh)]
	resource = null
	scene.free()
	await _collect_wrappers()
	var cleanup := refs.all(func(ref: WeakRef): return ref.get_ref() == null)
	var passed := defaults and methods and detached and applied and queried and replaced and refused \
		and text and binary and strict and cleared and cleanup
	print("PATH_KEYED_NAVIGATION_TILES_SHARED defaults=", defaults, " methods=", methods, " detached=", detached,
		" applied=", applied, " queried=", queried, " replaced=", replaced, " refused=", refused,
		" text=", text, " binary=", binary, " cleared=", cleared, " cleanup=", cleanup)
	print("PATH_KEYED_NAVIGATION_TILES_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
