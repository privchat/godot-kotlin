extends SceneTree

class LocalRelay:
	extends Node

	func edit(tool: MeshDataTool, mesh: ArrayMesh, vertex_id: int, edge_id: int, face_id: int) -> bool:
		var vertex: Dictionary = tool.get_vertex_meta(0)
		var edge: Resource = tool.get_edge_meta(0)
		var face: Array = tool.get_face_meta(0)
		tool.set_vertex(0, Vector3(-1, 0, 0))
		var committed := tool.commit_to_surface(mesh) == OK
		tool.clear()
		return committed and tool.get_vertex_count() == 0 and vertex.asset == vertex.repeat \
			and vertex.asset.get_instance_id() == vertex_id and edge.get_instance_id() == edge_id \
			and face[0].get_instance_id() == face_id and vertex.offsets == PackedVector3Array([Vector3(2, 3, 4)]) \
			and face[1] == PackedInt32Array([0, 1, 2]) and face[2] == null

const INDICES := [0, 1, 2, 0, 2, 3]

func _initialize() -> void:
	call_deferred("_run")

func _square() -> ArrayMesh:
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = PackedVector3Array([Vector3(0, 0, 0), Vector3(2, 0, 0), Vector3(2, 2, 0), Vector3(0, 2, 0)])
	arrays[Mesh.ARRAY_INDEX] = PackedInt32Array(INDICES)
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	return mesh

func _geometry(mesh: ArrayMesh) -> bool:
	if mesh == null or mesh.get_surface_count() != 1:
		return false
	var arrays := mesh.surface_get_arrays(0)
	var rebuilt := MeshDataTool.new()
	return rebuilt.create_from_surface(mesh, 0) == OK and rebuilt.get_vertex_count() == 4 \
		and rebuilt.get_edge_count() == 5 and rebuilt.get_face_count() == 2 \
		and rebuilt.get_vertex(0) == Vector3(-1, 0, 0) and rebuilt.get_vertex(1) == Vector3(2, 0, 0) \
		and arrays[Mesh.ARRAY_INDEX] == PackedInt32Array(INDICES) \
		and rebuilt.get_vertex_meta(0) == null and rebuilt.get_edge_meta(0) == null and rebuilt.get_face_meta(0) == null

func _round_trip(mesh: ArrayMesh, extension: String) -> bool:
	var path := "user://meshdata-metadata" + extension
	var saved := ResourceSaver.save(mesh, path) == OK
	var loaded := ResourceLoader.load(path, "ArrayMesh", ResourceLoader.CACHE_MODE_IGNORE) as ArrayMesh if saved else null
	var valid := _geometry(loaded)
	DirAccess.remove_absolute(path)
	return valid

func _run() -> void:
	var relay: Node
	if "--stock" in OS.get_cmdline_user_args():
		relay = LocalRelay.new()
	else:
		var script := load("res://scripts/kotlin_meshdata_metadata.kt")
		if script == null or not script.can_instantiate():
			quit(1)
			return
		relay = script.new()
	root.add_child(relay)
	var source := _square()
	var target := ArrayMesh.new()
	var tool := MeshDataTool.new()
	var input := tool.create_from_surface(source, 0) == OK
	var vertex := PlaceholderTexture2D.new()
	var edge := StandardMaterial3D.new()
	var face := BoxShape3D.new()
	var ids := [vertex.get_instance_id(), edge.get_instance_id(), face.get_instance_id()]
	tool.set_vertex_meta(0, {"asset": vertex, "repeat": vertex, "offsets": PackedVector3Array([Vector3(2, 3, 4)])})
	tool.set_edge_meta(0, edge)
	tool.set_face_meta(0, [face, PackedInt32Array([0, 1, 2]), null])
	var rejected := true
	if relay.has_method("reject_invalid"):
		rejected = relay.call("reject_invalid", tool) and tool.get_edge_meta(0) == edge \
			and tool.get_vertex_count() == 4 and tool.get_face_count() == 2
		print("MESHDATA_METADATA_NATIVE rejected=", rejected)
	vertex = null
	edge = null
	face = null
	var held := ids.all(func(id: int) -> bool: return is_instance_id_valid(id))
	var edited: bool = relay.call("edit", tool, target, ids[0], ids[1], ids[2])
	var geometry: bool = _geometry(target) and source.surface_get_arrays(0)[Mesh.ARRAY_VERTEX][0] == Vector3.ZERO
	var text := _round_trip(target, ".tres")
	var binary := _round_trip(target, ".res")
	if relay.has_method("settle_managed_references"):
		relay.call("settle_managed_references")
	var released := held and ids.all(func(id: int) -> bool: return not is_instance_id_valid(id))
	relay.free()
	print("MESHDATA_METADATA input=", input, " edited=", edited, " geometry=", geometry,
		" text=", text, " binary=", binary, " released=", released)
	var ok: bool = rejected and input and edited and geometry and text and binary and released
	print("MESHDATA_METADATA_RESULT failures=", 0 if ok else 1)
	quit(0 if ok else 1)
