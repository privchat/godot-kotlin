extends SceneTree

func _initialize() -> void:
	_run.call_deferred()

func typed_shapes(shapes: Array) -> bool:
	return shapes.get_typed_builtin() == TYPE_ARRAY

func _run() -> void:
	var script := load("res://scripts/kotlin_blend_shape_mesh.kt") as Script
	var mesh := script.new() as Mesh if script and script.can_instantiate() else null
	if mesh == null:
		print("MESH_BLEND_SHAPES_RESULT failures=1")
		quit(1)
		return
	var tall := PackedVector3Array([Vector3.ZERO, Vector3(2, 0, 0), Vector3(0, 3, 0)])
	var raised := PackedVector3Array([Vector3(0, 0, 2), Vector3(2, 0, 2), Vector3(0, 2, 2)])
	var normals := PackedVector3Array([Vector3.BACK, Vector3.BACK, Vector3.BACK])
	var tangents := PackedFloat32Array([1, 0, 0, 1, 1, 0, 0, 1, 1, 0, 0, 1])
	var shapes := mesh.surface_get_blend_shape_arrays(0)
	var exact: bool = typed_shapes(shapes) and shapes.size() == 2 and shapes[0].size() == Mesh.ARRAY_MAX \
		and shapes[1].size() == Mesh.ARRAY_MAX and shapes[0][Mesh.ARRAY_VERTEX] == tall \
		and shapes[1][Mesh.ARRAY_VERTEX] == raised and shapes[0][Mesh.ARRAY_NORMAL] == normals \
		and shapes[1][Mesh.ARRAY_TANGENT] == tangents and shapes[1][Mesh.ARRAY_INDEX] == null
	var detached := false
	var imported := false
	var surface := false
	if exact:
		shapes[0][Mesh.ARRAY_VERTEX] = PackedVector3Array()
		shapes.clear()
		detached = mesh.surface_get_blend_shape_arrays(0)[0][Mesh.ARRAY_VERTEX] == tall
		var importer := ImporterMesh.from_mesh(mesh)
		imported = importer.get_surface_count() == 1 and importer.get_blend_shape_count() == 2 \
			and importer.get_blend_shape_name(0) == &"Tall" and importer.get_blend_shape_name(1) == &"Raised" \
			and importer.get_surface_blend_shape_arrays(0, 0)[Mesh.ARRAY_VERTEX] == tall \
			and importer.get_surface_blend_shape_arrays(0, 1)[Mesh.ARRAY_VERTEX] == raised
		var tool := SurfaceTool.new()
		tool.create_from_blend_shape(mesh, 0, "Raised")
		var arrays := tool.commit_to_arrays()
		surface = arrays.size() == Mesh.ARRAY_MAX and arrays[Mesh.ARRAY_VERTEX] == raised \
			and arrays[Mesh.ARRAY_NORMAL] == normals and arrays[Mesh.ARRAY_TANGENT] == tangents \
			and arrays[Mesh.ARRAY_INDEX] == PackedInt32Array([0, 1, 2])
	var wrong := mesh.surface_get_blend_shape_arrays(7)
	var empty := typed_shapes(wrong) and wrong.is_empty()
	var bounds := true
	if mesh.has_method("kotlin_blend_test_mode"):
		var refused := true
		for mode in range(1, 7):
			mesh.call("kotlin_blend_test_mode", mode)
			var invalid := mesh.surface_get_blend_shape_arrays(0)
			refused = typed_shapes(invalid) and invalid.is_empty() and refused
		mesh.call("kotlin_blend_test_mode", 0)
		var restored := mesh.surface_get_blend_shape_arrays(0).size() == 2
		print("MESH_BLEND_SHAPES_KOTLIN refused=", refused, " restored=", restored)
		bounds = refused and restored

	var lifetime: WeakRef = weakref(mesh)
	mesh = null
	if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
		var gc := Node.new()
		gc.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _index in range(3):
			gc.call("CollectWrappers")
			await process_frame
		gc.free()
	await process_frame
	var freed: bool = lifetime.get_ref() == null
	print("MESH_BLEND_SHAPES_SHARED exact=", exact, " detached=", detached, " imported=", imported,
		" surface=", surface, " empty=", empty, " released=", freed)
	var passed := exact and detached and imported and surface and empty and freed and bounds
	print("MESH_BLEND_SHAPES_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
