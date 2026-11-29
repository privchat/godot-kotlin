extends SceneTree

func _initialize() -> void:
	_probe.call_deferred()

func _probe() -> void:
	var script := load("res://scripts/kotlin_projected_obstructions_3d.kt") as Script
	var fixture := script.new() as Resource if script and script.can_instantiate() else null
	if fixture == null:
		print("PROJECTED_OBSTRUCTIONS_3D_RESULT failures=1")
		quit(1)
		return
	var source := NavigationMeshSourceGeometryData3D.new()
	var floor := _box(0, 0, 24, 24)
	source.add_faces(PackedVector3Array([floor[0], floor[1], floor[2], floor[0], floor[2], floor[3]]), Transform3D.IDENTITY)
	var solid := _box(5, 5, 8, 8)
	var carved := _box(14, 5, 17, 8)
	var high := _box(5, 14, 8, 17)
	var faces := source.get_vertices()
	var replaced: bool = fixture.call("replace_all", source, solid, carved, high) == true
	var records := source.get_projected_obstructions()
	var exact: bool = replaced and records.size() == 3 		and records[0].version == 1 and records[0].elevation == -1 and records[0].height == 3 		and records[1].carve and not records[0].carve and not records[2].carve 		and records[2].elevation == 5 and records[2].height == 2 		and records[0].vertices == PackedFloat32Array([5, 0, 5, 8, 0, 5, 8, 0, 8, 5, 0, 8])
	var remember: bool = fixture.call("remember", source) == true
	if exact:
		records[0].vertices = PackedFloat32Array()
	records.clear()
	var detached: bool = remember and fixture.call("matches", source) == true
	var mesh := _bake(source)
	var holes := not _covered(mesh, Vector2(6.5, 6.5)) and not _covered(mesh, Vector2(15.5, 6.5))
	var range_ok := _covered(mesh, Vector2(6.5, 15.5)) and _covered(mesh, Vector2(20, 20))
	var inflation := not _covered(mesh, Vector2(4.5, 6.5)) and _covered(mesh, Vector2(13.5, 6.5))
	var enormous := PackedVector3Array()
	enormous.resize(4097)
	var refused := true
	for row in [
		[PackedVector3Array([Vector3.ZERO, Vector3.UP, Vector3(0, 2, 0)]), 0.0, 1.0],
		[PackedVector3Array([Vector3.ZERO, Vector3(INF, 0, 1), Vector3(2, 0, 2)]), 0.0, 1.0],
		[solid, INF, 1.0],
		[solid, 0.0, -1.0],
		[enormous, 0.0, 1.0],
	]:
		refused = fixture.call("reject_late", source, carved, row[0], row[1], row[2]) == true and refused
		refused = fixture.call("matches", source) == true and refused
	var binary := _round_trip(fixture, source, "res")
	var text := _round_trip(fixture, source, "tres")
	var cleared: bool = fixture.call("clear", source) == true and source.get_projected_obstructions().is_empty() 		and source.get_vertices() == faces and fixture.call("saved_complete") == true
	var rebuilt := _bake(source)
	cleared = cleared and _covered(rebuilt, Vector2(6.5, 6.5)) and _covered(rebuilt, Vector2(15.5, 6.5))
	var lifetime: WeakRef = weakref(source)
	source = null
	if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
		var gc := Node.new()
		gc.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for frame in range(3):
			gc.call("CollectWrappers")
			await process_frame
		gc.free()
	await process_frame
	var released: bool = lifetime.get_ref() == null
	print("PROJECTED_OBSTRUCTIONS_3D_SHARED exact=", exact, " detached=", detached, " holes=", holes,
		" height=", range_ok, " inflation=", inflation, " refused=", refused,
		" binary=", binary, " text=", text, " cleared=", cleared, " released=", released)
	var passed := exact and detached and holes and range_ok and inflation and refused and binary and text and cleared and released
	print("PROJECTED_OBSTRUCTIONS_3D_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)

func _box(x0: float, z0: float, x1: float, z1: float) -> PackedVector3Array:
	return PackedVector3Array([Vector3(x0, 0, z0), Vector3(x1, 0, z0), Vector3(x1, 0, z1), Vector3(x0, 0, z1)])

func _bake(source: NavigationMeshSourceGeometryData3D) -> NavigationMesh:
	var mesh := NavigationMesh.new()
	mesh.cell_size = 0.25
	mesh.cell_height = 0.25
	mesh.agent_radius = 1
	NavigationServer3D.bake_from_source_geometry_data(mesh, source)
	return mesh

func _covered(mesh: NavigationMesh, point: Vector2) -> bool:
	var vertices := mesh.get_vertices()
	for index in range(mesh.get_polygon_count()):
		var outline := PackedVector2Array()
		for vertex_index in mesh.get_polygon(index):
			var vertex := vertices[vertex_index]
			outline.append(Vector2(vertex.x, vertex.z))
		if Geometry2D.is_point_in_polygon(point, outline):
			return true
	return false

func _round_trip(fixture: Resource, source: NavigationMeshSourceGeometryData3D, extension: String) -> bool:
	var path := "user://projection-3d-%d.%s" % [OS.get_process_id(), extension]
	if ResourceSaver.save(source, path) != OK:
		return false
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) as NavigationMeshSourceGeometryData3D
	DirAccess.remove_absolute(ProjectSettings.globalize_path(path))
	return loaded != null and fixture.call("matches", loaded) == true
