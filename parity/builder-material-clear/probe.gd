extends SceneTree

class LocalRelay:
	extends Node

	func set_surface_material(surface: SurfaceTool, value: Material) -> void:
		surface.set_material(value)

	func set_mesh_data_material(mesh_data: MeshDataTool, value: Material) -> void:
		mesh_data.set_material(value)

func _initialize() -> void:
	call_deferred("_run")

func _same_geometry(first: ArrayMesh, second: ArrayMesh) -> bool:
	var first_arrays := first.surface_get_arrays(0)
	var second_arrays := second.surface_get_arrays(0)
	return first_arrays[Mesh.ARRAY_VERTEX] == second_arrays[Mesh.ARRAY_VERTEX] \
		and first_arrays[Mesh.ARRAY_INDEX] == second_arrays[Mesh.ARRAY_INDEX] \
		and first_arrays[Mesh.ARRAY_NORMAL] == second_arrays[Mesh.ARRAY_NORMAL]

func _run() -> void:
	var relay: Node
	if "--stock" in OS.get_cmdline_user_args():
		relay = LocalRelay.new()
	else:
		var script := load("res://scripts/kotlin_builder_material_clear.kt")
		if script == null or not script.can_instantiate():
			quit(1)
			return
		relay = script.new()
	root.add_child(relay)
	var surface := SurfaceTool.new()
	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	surface.add_vertex(Vector3.ZERO)
	surface.add_vertex(Vector3.RIGHT)
	surface.add_vertex(Vector3.UP)
	surface.index()
	surface.generate_normals()
	var first := StandardMaterial3D.new()
	first.albedo_color = Color.RED
	var second := StandardMaterial3D.new()
	second.albedo_color = Color.BLUE
	var ids := [first.get_instance_id(), second.get_instance_id()]
	relay.call("set_surface_material", surface, first)
	var painted := surface.commit()
	relay.call("set_surface_material", surface, null)
	var bare := surface.commit()
	var first_ok := painted.surface_get_material(0) == first and bare.surface_get_material(0) == null \
		and _same_geometry(painted, bare) and bare.surface_get_array_index_len(0) == 3

	var mesh_data := MeshDataTool.new()
	var imported := mesh_data.create_from_surface(painted, 0) == OK and mesh_data.get_material() == first
	mesh_data.set_vertex(1, Vector3(2, 0, 0))
	relay.call("set_mesh_data_material", mesh_data, second)
	var edited := ArrayMesh.new()
	var edited_ok := mesh_data.commit_to_surface(edited) == OK and edited.surface_get_material(0) == second
	relay.call("set_mesh_data_material", mesh_data, null)
	var detached := ArrayMesh.new()
	var second_ok := mesh_data.commit_to_surface(detached) == OK and detached.surface_get_material(0) == null \
		and mesh_data.get_material() == null and _same_geometry(detached, edited)
	var previous := edited.surface_get_material(0) == second and painted.surface_get_material(0) == first \
		and detached.get_aabb().size.x == 2.0 and bare.get_aabb().size.x == 1.0
	var saved := _roundtrip(bare) and _roundtrip(detached)
	first = null
	second = null
	if relay.has_method("settle_managed_references"):
		relay.call("settle_managed_references")
	await process_frame
	var retained := is_instance_id_valid(ids[0]) and is_instance_id_valid(ids[1])
	painted = null
	edited = null
	if relay.has_method("settle_managed_references"):
		relay.call("settle_managed_references")
	var released := false
	for _frame in range(8):
		await process_frame
		released = not is_instance_id_valid(ids[0]) and not is_instance_id_valid(ids[1])
		if released:
			break
	var reusable := surface.commit().surface_get_material(0) == null and mesh_data.get_material() == null
	var failures := 0 if first_ok and imported and edited_ok and second_ok and previous and saved \
		and retained and released and reusable else 1
	print("BUILDER_MATERIAL_CLEAR surface=", first_ok, " imported=", imported, " edited=", edited_ok,
		" mesh_data=", second_ok, " previous=", previous, " saved=", saved, " retained=", retained,
		" released=", released, " reusable=", reusable)
	print("BUILDER_MATERIAL_CLEAR_RESULT failures=", failures)
	quit(failures)

func _roundtrip(source: ArrayMesh) -> bool:
	for extension in ["tres", "res"]:
		var path := "user://builder-material-clear.%s" % extension
		if ResourceSaver.save(source, path) != OK:
			return false
		var copy := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) as ArrayMesh
		DirAccess.remove_absolute(path)
		if copy == null or copy.surface_get_material(0) != null or not _same_geometry(source, copy):
			return false
	return true
