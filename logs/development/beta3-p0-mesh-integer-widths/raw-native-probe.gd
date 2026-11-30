extends SceneTree

func _initialize() -> void:
	var width := 1 << 32
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = PackedVector3Array([Vector3.ZERO, Vector3.RIGHT, Vector3.UP])
	arrays[Mesh.ARRAY_INDEX] = PackedInt32Array([0, 1, 2])
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	mesh.surface_set_name(0, "first")
	mesh.surface_set_name(1, "second")
	mesh.surface_set_name(width, "aliased")
	var surface: bool = mesh.surface_get_name(0) == "aliased"
	var data := MeshDataTool.new()
	data.create_from_surface(mesh, 0)
	data.set_vertex(-width, Vector3.ONE)
	var vertex: bool = data.get_vertex(0) == Vector3.ONE
	var importer := ImporterMesh.new()
	importer.add_surface(Mesh.PRIMITIVE_TRIANGLES, arrays)
	importer.set_surface_name(width, "aliased")
	var imported: bool = importer.get_surface_name(0) == "aliased"
	mesh.surface_remove(width)
	var removed: bool = mesh.get_surface_count() == 1 and mesh.surface_get_name(0) == "second"
	print("MESH_INT32_RAW surface=", surface, " vertex=", vertex, " importer=", imported, " removed=", removed)
	quit(0 if surface and vertex and imported and removed else 1)
