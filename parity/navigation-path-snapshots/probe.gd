extends SceneTree

func _initialize() -> void:
	_check.call_deferred()

func _check() -> void:
	var script := load("res://scripts/kotlin_navigation_path_snapshots.kt") as Script
	var fixture := script.new() as Resource if script and script.can_instantiate() else null
	if fixture == null:
		print("NAVIGATION_PATH_SNAPSHOTS_RESULT failures=1")
		quit(1)
		return
	var claim2d := await _exercise(fixture, false)
	var claim3d := await _exercise(fixture, true)
	# Snapshots still own their copied data after the caller's buffers and server RIDs are gone.
	var detached: bool = fixture.call("saved_paths_alive") == true
	if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
		var gc := Node.new()
		gc.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for frame in range(3):
			gc.call("CollectWrappers")
			await process_frame
		gc.free()
	var passed := claim2d and claim3d and detached
	print("NAVIGATION_PATH_SNAPSHOTS_SHARED 2d=", claim2d, " 3d=", claim3d, " detached=", detached)
	print("NAVIGATION_PATH_SNAPSHOTS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)

func _exercise(fixture: Resource, three: bool) -> bool:
	var server = NavigationServer3D if three else NavigationServer2D
	var method := "query_3d" if three else "query_2d"
	var map: RID = server.map_create()
	server.map_set_active(map, true)
	server.map_set_use_async_iterations(map, false)
	server.map_set_link_connection_radius(map, 0.5)
	var regions: Array[RID] = []
	for x in [0, 20]:
		var region: RID = server.region_create()
		server.region_set_use_async_iterations(region, false)
		if three:
			var mesh := NavigationMesh.new()
			mesh.vertices = PackedVector3Array([Vector3(x, 0, 0), Vector3(x, 0, 10), Vector3(x + 10, 0, 10), Vector3(x + 10, 0, 0)])
			mesh.add_polygon(PackedInt32Array([0, 1, 2, 3]))
			server.region_set_navigation_mesh(region, mesh)
		else:
			var polygon := NavigationPolygon.new()
			polygon.vertices = PackedVector2Array([Vector2(x, 0), Vector2(x + 10, 0), Vector2(x + 10, 10), Vector2(x, 10)])
			polygon.add_polygon(PackedInt32Array([0, 1, 2, 3]))
			server.region_set_navigation_polygon(region, polygon)
		server.region_set_map(region, map)
		server.region_set_owner_id(region, 901 if x == 0 else 903)
		regions.append(region)
	var link: RID = server.link_create()
	server.link_set_start_position(link, Vector3(9, 0, 5) if three else Vector2(9, 5))
	server.link_set_end_position(link, Vector3(21, 0, 5) if three else Vector2(21, 5))
	server.link_set_map(link, map)
	server.link_set_owner_id(link, 902)
	server.map_force_update(map)
	var parameters = NavigationPathQueryParameters3D.new() if three else NavigationPathQueryParameters2D.new()
	var width_check := "navigation_widths_3d" if three else "navigation_widths_2d"
	var widths: bool = fixture.call(width_check, parameters, map, regions[0], link)
	print("NAVIGATION_INTEGER_WIDTHS ", "3d" if three else "2d", " exact_and_refused=", widths)
	var result = NavigationPathQueryResult3D.new() if three else NavigationPathQueryResult2D.new()
	var start = Vector3(2, 0, 5) if three else Vector2(2, 5)
	var finish = Vector3(28, 0, 5) if three else Vector2(28, 5)
	parameters.map = map
	parameters.start_position = start
	parameters.target_position = finish
	parameters.metadata_flags = 7
	var all_status: int = fixture.call(method, parameters, result, true)
	var all_columns := all_status == 2
	all_columns = all_columns and result.path.size() >= 4 and result.path[0].is_equal_approx(start) 		and result.path[-1].is_equal_approx(finish) and is_equal_approx(result.path_length, 26.0) 		and link in result.path_rids and 902 in result.path_owner_ids and 1 in result.path_types
	if not all_columns:
		print("NAVIGATION_PATH_DIAGNOSTIC ", method, " status=", all_status, " path=", result.path,
			" length=", result.path_length, " types=", result.path_types, " rids=", result.path_rids,
			" owners=", result.path_owner_ids, " iteration=", server.map_get_iteration_id(map),
			" map_regions=", server.map_get_regions(map), " map_links=", server.map_get_links(map))
	parameters.metadata_flags = 5
	var partial: bool = fixture.call(method, parameters, result, false) == 3 and result.path_rids.is_empty()
	parameters.metadata_flags = 0
	var omitted: bool = fixture.call(method, parameters, result, false) == 4 and result.path_types.is_empty() 		and result.path_rids.is_empty() and result.path_owner_ids.is_empty()
	var last = result.path
	parameters.map = RID()
	var refused: bool = fixture.call(method, parameters, result, false) == 0 and result.path == last
	var unsynced: RID = server.map_create()
	parameters.map = unsynced
	refused = fixture.call(method, parameters, result, false) == 0 and result.path == last and refused
	server.free_rid(unsynced)
	parameters.map = map
	parameters.start_position = Vector3(INF, 0, 5) if three else Vector2(INF, 5)
	refused = fixture.call(method, parameters, result, false) == 0 and result.path == last and refused
	parameters.start_position = start
	parameters.navigation_layers = 2
	parameters.metadata_flags = 7
	var empty: bool = fixture.call(method, parameters, result, false) == 1 and result.path.is_empty() 		and result.path_types.is_empty() and result.path_rids.is_empty() and result.path_owner_ids.is_empty() 		and result.path_length == 0.0
	server.free_rid(link)
	for region in regions:
		server.free_rid(region)
	server.free_rid(map)
	for frame in range(3):
		await physics_frame
	parameters.map = map
	refused = fixture.call(method, parameters, result, false) == 0 and result.path.is_empty() and refused
	print("NAVIGATION_PATH_SNAPSHOTS_DIMENSION ", "3d" if three else "2d", " linked=", all_columns,
		" partial=", partial, " omitted=", omitted, " refused=", refused, " empty=", empty)
	return widths and all_columns and partial and omitted and refused and empty
