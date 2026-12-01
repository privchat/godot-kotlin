extends SceneTree

const TRIANGLES := Mesh.PRIMITIVE_TRIANGLES
const INDEXED := Mesh.ARRAY_FORMAT_INDEX
const WRAP := 4294967296


func _initialize() -> void:
	_probe.call_deferred()


func _has_triangle(script: Script, vertices: int, indices: int, format: int, primitive: int) -> bool:
	# TriangleMesh is cached by Mesh. Each check must exercise the callbacks on a fresh object.
	var mesh := script.new() as Mesh
	mesh.call("kotlin_set_surface_values", vertices, indices, format, primitive)
	var triangle := mesh.generate_triangle_mesh()
	return triangle != null and triangle.get_faces().size() == 3


func _probe() -> void:
	var script := load("res://scripts/kotlin_blend_shape_mesh.kt") as Script
	if script == null or not script.can_instantiate():
		print("MESH_SURFACE_WIDTHS_RESULT script_unavailable")
		quit(1)
		return
	var indexed := _has_triangle(script, 3, 3, INDEXED, TRIANGLES)
	var unindexed := _has_triangle(script, 3, 0, 0, TRIANGLES)
	var uint32_format := _has_triangle(script, 3, 3, 2147483648 | INDEXED, TRIANGLES)
	var empty := not _has_triangle(script, 0, 0, INDEXED, TRIANGLES)
	var skipped := not _has_triangle(script, 3, 3, INDEXED, Mesh.PRIMITIVE_LINES)
	var csharp := "--csharp" in OS.get_cmdline_user_args()
	var refused := PackedStringArray()
	if not csharp:
		for values in [
			[WRAP + 3, 0, 0, TRIANGLES],
			[-WRAP + 3, 0, 0, TRIANGLES],
			[3, WRAP + 3, INDEXED, TRIANGLES],
			[3, -WRAP + 3, INDEXED, TRIANGLES],
			[3, 3, INDEXED, WRAP + TRIANGLES],
			[3, 3, INDEXED, -WRAP + TRIANGLES],
		]:
			refused.append(str(not _has_triangle(script, values[0], values[1], values[2], values[3])))
		# A rejected format uses Godot's default (unindexed), so the zero index count is ignored.
		refused.append(str(_has_triangle(script, 3, 0, WRAP + INDEXED, TRIANGLES)))
		refused.append(str(_has_triangle(script, 3, 0, -WRAP + INDEXED, TRIANGLES)))
	var recovered := _has_triangle(script, 3, 3, INDEXED, TRIANGLES)
	print("MESH_SURFACE_WIDTHS_SHARED indexed=", indexed, " unindexed=", unindexed,
		" uint32_format=", uint32_format, " empty=", empty, " skipped=", skipped, " recovered=", recovered)
	print("MESH_SURFACE_WIDTHS_REFUSALS ", "typed" if csharp else ",".join(refused))
	var passed := indexed and unindexed and uint32_format and empty and skipped and recovered
	passed = passed and (csharp or refused.count("true") == 8)
	print("MESH_SURFACE_WIDTHS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
