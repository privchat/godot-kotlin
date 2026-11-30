extends SceneTree

func _initialize() -> void:
	var width := 1 << 32
	var curve := Curve.new()
	curve.add_point(Vector2.ZERO)
	curve.point_count = width
	var scalar_count := curve.point_count == 0
	var curve2d := Curve2D.new()
	curve2d.add_point(Vector2.ZERO)
	curve2d.set_point_position(width, Vector2.ONE)
	var path_2d := curve2d.get_point_position(0) == Vector2.ONE
	var curve3d := Curve3D.new()
	curve3d.add_point(Vector3.ZERO)
	curve3d.point_count = width
	var path_3d := curve3d.point_count == 0
	var line := Line2D.new()
	line.add_point(Vector2.ZERO)
	line.add_point(Vector2.ONE)
	line.remove_point(-width)
	var line_edit := line.get_point_count() == 1 and line.get_point_position(0) == Vector2.ONE
	line.free()
	var polygon := Polygon2D.new()
	polygon.polygon = PackedVector2Array([Vector2.ZERO, Vector2.RIGHT, Vector2.ONE, Vector2(0.5, 0.5)])
	polygon.internal_vertex_count = width + 1
	var polygon_write := polygon.internal_vertex_count == 1
	polygon.free()
	print("GEOMETRY_INT32_RAW scalar_count=", scalar_count, " path_2d=", path_2d, " path_3d=", path_3d,
		" line_edit=", line_edit, " polygon_write=", polygon_write)
	quit(0 if scalar_count and path_2d and path_3d and line_edit and polygon_write else 1)
