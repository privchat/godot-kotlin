extends SceneTree

class LocalRelay:
	extends Node
	var captured: Array[ArrayMesh] = [null, null, null]

	func capture_first(shape: CSGShape3D, child: CSGShape3D) -> bool:
		var first := shape.get_meshes()
		var again := shape.get_meshes()
		if first.size() != 2 or again.size() != 2 or not child.get_meshes().is_empty():
			return false
		captured[0] = first[1] as ArrayMesh
		captured[1] = again[1] as ArrayMesh
		return first[0] == Transform3D.IDENTITY and again[0] == Transform3D.IDENTITY \
			and captured[0] == captured[1] and captured[0] == shape.bake_static_mesh()

	func capture_rebuilt(shape: CSGShape3D) -> bool:
		var rebuilt := shape.get_meshes()
		if rebuilt.size() != 2:
			return false
		captured[2] = rebuilt[1] as ArrayMesh
		return rebuilt[0] == Transform3D.IDENTITY and captured[2] != captured[1]

	func check_held(first_id: int, next_id: int) -> bool:
		return captured[0].get_instance_id() == first_id and captured[1].get_instance_id() == first_id \
			and captured[2].get_instance_id() == next_id and captured[0].get_aabb().size.x == 4.0 \
			and captured[2].get_aabb().size.x == 6.0

	func release_slot(slot: int) -> void:
		captured[slot] = null

func _initialize() -> void:
	call_deferred("_run")

func _frames() -> void:
	for _frame in range(4):
		await process_frame

func _mesh_info(shape: CSGShape3D) -> Dictionary:
	var meshes := shape.get_meshes()
	if meshes.size() != 2 or not meshes[1] is ArrayMesh:
		return {}
	var mesh: ArrayMesh = meshes[1]
	return {"id": mesh.get_instance_id(), "aabb": mesh.get_aabb(), "surfaces": mesh.get_surface_count(),
		"vertices": mesh.surface_get_arrays(0)[Mesh.ARRAY_VERTEX].size()}

func _run() -> void:
	var relay: Node
	if "--stock" in OS.get_cmdline_user_args():
		relay = LocalRelay.new()
	else:
		var script := load("res://scripts/kotlin_csg_mesh_ownership.kt")
		if script == null or not script.can_instantiate():
			quit(1)
			return
		relay = script.new()
	root.add_child(relay)

	var shape := CSGCombiner3D.new()
	var box := CSGBox3D.new()
	box.size = Vector3(4, 3, 2)
	shape.add_child(box)
	var cutter := CSGBox3D.new()
	cutter.size = Vector3(0.8, 4, 0.75)
	cutter.position = Vector3(1, 0, 0)
	cutter.operation = CSGShape3D.OPERATION_SUBTRACTION
	shape.add_child(cutter)
	var empty := shape.get_meshes().is_empty() and box.get_meshes().is_empty()
	root.add_child(shape)
	await _frames()
	var before := _mesh_info(shape)
	if before.is_empty():
		print("CSG_MESH_OWNERSHIP_RESULT failures=1 no_mesh=true")
		quit(1)
		return
	var first_id: int = before.id
	var shape_matches: bool = before.aabb.size == Vector3(4, 3, 2) and before.vertices > 36 and before.surfaces == 1
	var across: bool = relay.call("capture_first", shape, box)
	var legacy := true
	if relay.has_method("legacy_refused"):
		legacy = relay.call("legacy_refused", shape) == true
		print("CSG_MESH_OWNERSHIP_NATIVE refused_borrow=", legacy)
	box.size = Vector3(6, 3, 2)
	await _frames()
	var after := _mesh_info(shape)
	if after.is_empty():
		print("CSG_MESH_OWNERSHIP_RESULT failures=1 no_rebuilt_mesh=true")
		quit(1)
		return
	var next_id: int = after.id
	var changed: bool = after.aabb.size == Vector3(6, 3, 2) and first_id != next_id and after.vertices > 36
	var roots: bool = relay.call("capture_rebuilt", shape)
	var saved := _roundtrip(shape, after.aabb)
	shape.free()

	var retained: bool = is_instance_id_valid(first_id) and is_instance_id_valid(next_id) \
		and relay.call("check_held", first_id, next_id)
	relay.call("release_slot", 0)
	await _collect()
	var independent := is_instance_id_valid(first_id) and is_instance_id_valid(next_id)
	relay.call("release_slot", 1)
	await _collect()
	var explicit := not is_instance_id_valid(first_id) and is_instance_id_valid(next_id)
	relay.free()
	await _collect()
	var released := not is_instance_id_valid(next_id)
	var failures := 0 if empty and shape_matches and across and legacy and changed and roots and saved \
		and retained and independent and explicit and released else 1
	print("CSG_MESH_OWNERSHIP empty=", empty, " baked=", shape_matches, " rows=", across and roots,
		" rebuilt=", changed, " saved=", saved, " retained=", retained,
		" independent=", independent, " explicit=", explicit, " owner_drop=", released)
	print("CSG_MESH_OWNERSHIP_RESULT failures=", failures)
	quit(failures)

func _collect() -> void:
	if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
		var gc := Node.new()
		gc.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _frame in range(3):
			gc.call("CollectWrappers")
			await process_frame
		gc.free()
	await process_frame

func _roundtrip(shape: CSGShape3D, aabb: AABB) -> bool:
	var rows := shape.get_meshes()
	var mesh: ArrayMesh = rows[1]
	for extension in ["tres", "res"]:
		var path := "user://csg-shape-ownership.%s" % extension
		if ResourceSaver.save(mesh, path) != OK:
			return false
		var copy := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) as ArrayMesh
		DirAccess.remove_absolute(path)
		if copy == null or copy.get_aabb() != aabb or copy.get_surface_count() != mesh.get_surface_count():
			return false
	return true
