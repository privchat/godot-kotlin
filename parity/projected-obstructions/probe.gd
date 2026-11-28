extends SceneTree

func _initialize() -> void:
	_probe.call_deferred()

func _probe() -> void:
	var script := load("res://scripts/kotlin_projected_obstructions.kt") as Script
	var fixture := script.new() as Resource if script and script.can_instantiate() else null
	if fixture == null:
		print("PROJECTED_OBSTRUCTIONS_RESULT failures=1")
		quit(1)
		return
	var source := NavigationMeshSourceGeometryData2D.new()
	var floor_outline := _box(Vector2.ZERO, Vector2(100, 100))
	source.add_traversable_outline(floor_outline)
	var solid := _box(Vector2(20, 20), Vector2(30, 30))
	var carved := _box(Vector2(60, 20), Vector2(70, 30))

	var replaced: bool = fixture.call("replace_pair", source, solid, carved) == true
	var records := source.get_projected_obstructions()
	var exact: bool = replaced and records.size() == 2 and records[0].version == 1 and records[1].version == 1 \
		and typeof(records[0].vertices) == TYPE_PACKED_FLOAT32_ARRAY and typeof(records[1].vertices) == TYPE_PACKED_FLOAT32_ARRAY \
		and records[0].vertices == PackedFloat32Array([20, 20, 30, 20, 30, 30, 20, 30]) \
		and not records[0].carve and records[1].carve and fixture.call("matches", source, solid, carved) == true
	if exact:
		records[0].vertices = PackedFloat32Array()
		records.clear()
	var detached: bool = fixture.call("matches", source, solid, carved) == true
	var clipped := _bake(source)
	var centers := not _covered(clipped, Vector2(25, 25)) and not _covered(clipped, Vector2(65, 25))
	var radius := not _covered(clipped, Vector2(18.5, 25)) and _covered(clipped, Vector2(58.5, 25)) \
		and _covered(clipped, Vector2(10, 10))
	var huge := PackedVector2Array()
	huge.resize(4097)
	var refused := true
	for bad in [
		PackedVector2Array([Vector2.ZERO, Vector2.ONE]),
		PackedVector2Array([Vector2.ZERO, Vector2.ONE, Vector2(2, 2)]),
		PackedVector2Array([Vector2.ZERO, Vector2(INF, 1), Vector2(2, 2)]),
		huge,
	]:
		refused = fixture.call("replace_pair", source, carved, bad) == false and refused
		refused = fixture.call("matches", source, solid, carved) == true and refused
	var binary := _round_trip(fixture, source, solid, carved, "res")
	var text := _round_trip(fixture, source, solid, carved, "tres")
	var cleared: bool = fixture.call("clear", source) == true and source.get_projected_obstructions().is_empty() \
		and source.get_traversable_outlines() == [floor_outline]
	var restored := _bake(source)
	cleared = cleared and _covered(restored, Vector2(25, 25)) and _covered(restored, Vector2(65, 25))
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
	print("PROJECTED_OBSTRUCTIONS_SHARED exact=", exact, " detached=", detached, " centers=", centers,
		" radius=", radius, " refused=", refused, " binary=", binary, " text=", text,
		" cleared=", cleared, " released=", released)
	var passed := exact and detached and centers and radius and refused and binary and text and cleared and released
	print("PROJECTED_OBSTRUCTIONS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)


func _box(minimum: Vector2, maximum: Vector2) -> PackedVector2Array:
	return PackedVector2Array([minimum, Vector2(maximum.x, minimum.y), maximum, Vector2(minimum.x, maximum.y)])

func _bake(source: NavigationMeshSourceGeometryData2D) -> NavigationPolygon:
	var polygon := NavigationPolygon.new()
	polygon.agent_radius = 3
	NavigationServer2D.bake_from_source_geometry_data(polygon, source)
	return polygon

func _covered(polygon: NavigationPolygon, point: Vector2) -> bool:
	var vertices := polygon.get_vertices()
	for polygon_index in range(polygon.get_polygon_count()):
		var outline := PackedVector2Array()
		for vertex_index in polygon.get_polygon(polygon_index):
			outline.append(vertices[vertex_index])
		if Geometry2D.is_point_in_polygon(point, outline):
			return true
	return false

func _round_trip(fixture: Resource, source: NavigationMeshSourceGeometryData2D,
		solid: PackedVector2Array, carved: PackedVector2Array, extension: String) -> bool:
	var path := "user://projection-%d.%s" % [OS.get_process_id(), extension]
	if ResourceSaver.save(source, path) != OK:
		return false
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) as NavigationMeshSourceGeometryData2D
	var removed := DirAccess.remove_absolute(path) == OK
	return loaded != null and removed and fixture.call("matches", loaded, solid, carved) == true
