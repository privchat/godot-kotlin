extends SceneTree

class LocalRelay:
	extends Node

	func append_tile(source: NavigationMeshSourceGeometryData3D, left: float) -> bool:
		source.append_arrays(
			PackedFloat32Array([left, 0, 0, left + 4, 0, 0, left + 4, 0, 4, left, 0, 4]),
			PackedInt32Array([0, 2, 1, 0, 3, 2]))
		return true

func _initialize() -> void:
	call_deferred("_run")

func _run() -> void:
	var relay: Node
	if "--stock" in OS.get_cmdline_user_args():
		relay = LocalRelay.new()
	else:
		var script := load("res://scripts/kotlin_nav_indexed_source.kt")
		if script == null or not script.can_instantiate():
			quit(1)
			return
		relay = script.new()
	root.add_child(relay)
	var source := NavigationMeshSourceGeometryData3D.new()
	var source_id := source.get_instance_id()
	var first: bool = relay.call("append_tile", source, 0.0)
	var second: bool = relay.call("append_tile", source, 4.0)
	var native_vertices := source.get_vertices()
	var native_indices := source.get_indices()
	var bounds := source.get_bounds()
	var expected_vertices := PackedFloat32Array([0, 0, 0, 4, 0, 0, 4, 0, 4, 0, 0, 4, 4, 0, 0, 8, 0, 0, 8, 0, 4, 4, 0, 4])
	var staged := first and second and source.has_data() and native_vertices == expected_vertices \
		and native_indices == PackedInt32Array([0, 2, 1, 0, 3, 2, 4, 6, 5, 4, 7, 6]) \
		and bounds.position == Vector3.ZERO and bounds.size == Vector3(8, 0, 4)
	var rejected := true
	if relay.has_method("reject_invalid"):
		var refused: bool = relay.call("reject_invalid", source)
		var intact := source.get_vertices() == native_vertices and source.get_indices() == native_indices and source.get_bounds() == bounds
		rejected = refused and intact
		print("NAV_INDEXED_SOURCE_NATIVE refused=", refused, " intact=", intact)
	var mesh := NavigationMesh.new()
	mesh.cell_size = 0.25
	mesh.cell_height = 0.25
	mesh.agent_radius = 0.25
	mesh.agent_max_climb = 0.25
	mesh.agent_height = 1.0
	var callback := [0]
	NavigationServer3D.bake_from_source_geometry_data(mesh, source, func() -> void: callback[0] += 1)
	var baked: bool = callback[0] == 1 and mesh.get_polygon_count() > 0 and mesh.vertices.size() >= 4
	source.clear()
	var detached := not source.has_data() and mesh.get_polygon_count() > 0
	source = null
	if relay.has_method("settle_managed_references"):
		relay.call("settle_managed_references")
	await process_frame
	var released := not is_instance_id_valid(source_id)
	var region := NavigationRegion3D.new()
	region.navigation_mesh = mesh
	var map := root.world_3d.navigation_map
	var previous_iteration := NavigationServer3D.map_get_iteration_id(map)
	root.add_child(region)
	var start := Vector3(1, 0.25, 2)
	var finish := Vector3(7, 0.25, 2)
	var owner := region.get_rid()
	# Publishing an async navigation iteration can take more than four frames.
	# Confirm that this region is published before testing the route between the tiles.
	var deadline := Time.get_ticks_msec() + 5000
	var ready := false
	while Time.get_ticks_msec() < deadline:
		if (NavigationServer3D.map_get_iteration_id(map) != previous_iteration
			and NavigationServer3D.map_get_closest_point_owner(map, start) == owner):
			ready = true
			break
		await physics_frame
		await process_frame
	var walks := false
	if ready:
		var path := NavigationServer3D.map_get_path(map, start, finish, true)
		walks = path.size() >= 2 and path[0].distance_to(start) < 0.6 and path[-1].distance_to(finish) < 0.6
	else:
		print("NAV_INDEXED_SOURCE_SYNC timeout iteration=", NavigationServer3D.map_get_iteration_id(map),
			" previous=", previous_iteration, " region=", NavigationServer3D.region_get_iteration_id(owner))
	var saved := _roundtrip(mesh)
	var failures := 0 if staged and rejected and baked and detached and released and walks and saved else 1
	print("NAV_INDEXED_SOURCE staged=", staged, " baked=", baked, " detached=", detached, " released=", released,
		" path=", walks, " saved=", saved)
	print("NAV_INDEXED_SOURCE_RESULT failures=", failures)
	quit(failures)

func _roundtrip(mesh: NavigationMesh) -> bool:
	for extension in ["tres", "res"]:
		var address := "user://nav-indexed-source.%s" % extension
		if ResourceSaver.save(mesh, address) != OK:
			return false
		var copy := ResourceLoader.load(address, "", ResourceLoader.CACHE_MODE_IGNORE) as NavigationMesh
		DirAccess.remove_absolute(address)
		if copy == null or copy.vertices != mesh.vertices or copy.get_polygon_count() != mesh.get_polygon_count():
			return false
		for index in range(mesh.get_polygon_count()):
			if copy.get_polygon(index) != mesh.get_polygon(index):
				return false
	return true
