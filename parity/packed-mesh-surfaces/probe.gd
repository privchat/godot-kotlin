extends SceneTree

class LocalRelay:
	extends Node

	func transfer(tool: SurfaceTool, replay: SurfaceTool, importer: ImporterMesh, target: ArrayMesh, flags: int) -> bool:
		var first := tool.commit_to_arrays()
		tool.clear()
		replay.create_from_arrays(first)
		var replayed := replay.commit_to_arrays()
		replay.clear()
		importer.add_surface(Mesh.PRIMITIVE_TRIANGLES, replayed, [], {}, null, "float-custom", flags)
		var stored := importer.get_surface_arrays(0)
		var baked := importer.get_mesh()
		if baked == null or baked.get_surface_count() != 1:
			return false
		var copied := baked.surface_get_arrays(0)
		var copied_flags := baked.surface_get_format(0)
		importer.clear()
		baked.clear_surfaces()
		target.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, copied, [], {}, copied_flags)
		return first[Mesh.ARRAY_CUSTOM0] is PackedFloat32Array and replayed[Mesh.ARRAY_CUSTOM0] is PackedFloat32Array \
			and stored[Mesh.ARRAY_CUSTOM0] == first[Mesh.ARRAY_CUSTOM0] \
			and copied[Mesh.ARRAY_CUSTOM0] == first[Mesh.ARRAY_CUSTOM0]

	func write_packed_integers(stream: StreamPeerBuffer, navigation: NavigationMesh, gltf: GLTFState) -> bool:
		var bytes := PackedByteArray([0, 127, 128, 255])
		var written := stream.put_data(bytes) == OK
		navigation.add_polygon(PackedInt32Array([-2147483648, 0, 2147483647]))
		var rows: Array[PackedByteArray] = [PackedByteArray(), bytes]
		gltf.set_buffers(rows)
		return written

const FLOAT_FORMAT := Mesh.ARRAY_CUSTOM_RG_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT
const POSITIONS := [Vector3(0, 0, 0), Vector3(4, 0, 0), Vector3(0, 3, 0)]
const UVS := [Vector2(0, 0), Vector2(1, 0), Vector2(0, 1)]
const CUSTOM := [Vector2(0.25, 0.5), Vector2(1.5, 2.0), Vector2(-0.5, 4.0)]

func _initialize() -> void:
	call_deferred("_run")

func _tool() -> SurfaceTool:
	var tool := SurfaceTool.new()
	tool.begin(Mesh.PRIMITIVE_TRIANGLES)
	tool.set_custom_format(0, SurfaceTool.CUSTOM_RG_FLOAT)
	for i in range(POSITIONS.size()):
		tool.set_normal(Vector3(0, 0, 1))
		tool.set_uv(UVS[i])
		tool.set_color(Color(1, 0, 1, 1))
		tool.set_custom(0, Color(CUSTOM[i].x, CUSTOM[i].y, 0, 0))
		tool.add_vertex(POSITIONS[i])
	for index in [0, 2, 1]:
		tool.add_index(index)
	return tool

func _geometry(mesh: ArrayMesh) -> bool:
	if mesh == null or mesh.get_surface_count() != 1:
		return false
	var arrays := mesh.surface_get_arrays(0)
	return arrays[Mesh.ARRAY_VERTEX] == PackedVector3Array(POSITIONS) \
		and arrays[Mesh.ARRAY_INDEX] == PackedInt32Array([0, 2, 1]) \
		and arrays[Mesh.ARRAY_NORMAL][0].distance_to(Vector3(0, 0, 1)) < 0.00005 \
		and arrays[Mesh.ARRAY_TEX_UV] == PackedVector2Array(UVS) \
		and arrays[Mesh.ARRAY_COLOR] == PackedColorArray([Color.MAGENTA, Color.MAGENTA, Color.MAGENTA]) \
		and arrays[Mesh.ARRAY_CUSTOM0] == PackedFloat32Array([0.25, 0.5, 1.5, 2.0, -0.5, 4.0]) \
		and mesh.surface_get_primitive_type(0) == Mesh.PRIMITIVE_TRIANGLES \
		and mesh.get_faces().size() == 3

func _round_trip(mesh: ArrayMesh, extension: String) -> bool:
	var path := "user://packed-mesh-surfaces" + extension
	var saved := ResourceSaver.save(mesh, path) == OK
	var loaded := ResourceLoader.load(path, "ArrayMesh", ResourceLoader.CACHE_MODE_IGNORE) as ArrayMesh if saved else null
	var result := _geometry(loaded)
	loaded = null
	DirAccess.remove_absolute(path)
	return result

func _packed_integer_workflow(relay: Node) -> bool:
	var stream := StreamPeerBuffer.new()
	var navigation := NavigationMesh.new()
	var gltf := GLTFState.new()
	var written: bool = relay.call("write_packed_integers", stream, navigation, gltf)
	var expected := PackedByteArray([0, 127, 128, 255])
	var offsets := PackedInt32Array([-2147483648, 0, 2147483647])
	var refused := true
	if relay.has_method("reject_wide_packed_integers"):
		refused = relay.call("reject_wide_packed_integers", stream, navigation, gltf)
		print("PACKED_INTEGRAL_ARGUMENTS_NATIVE refused=", refused)
	var byte_values := stream.data_array == expected and stream.get_position() == expected.size()
	var int_values := navigation.get_polygon_count() == 1 and navigation.get_polygon(0) == offsets
	var rows := gltf.get_buffers()
	var packed_rows := rows.get_typed_builtin() == TYPE_PACKED_BYTE_ARRAY and rows == [PackedByteArray(), expected]
	print("PACKED_INTEGRAL_ARGUMENTS bytes=", byte_values, " int32=", int_values, " rows=", packed_rows)
	return written and byte_values and int_values and packed_rows and refused

func _run() -> void:
	var relay: Node
	if "--stock" in OS.get_cmdline_user_args():
		relay = LocalRelay.new()
	else:
		var script := load("res://scripts/kotlin_packed_mesh_surfaces.kt")
		if script == null or not script.can_instantiate():
			quit(1)
			return
		relay = script.new()
	root.add_child(relay)
	var tool := _tool()
	# Match the old Kotlin List route: losing only the explicit packed kind drops the custom channel on stock too.
	var untyped := tool.commit_to_arrays()
	untyped[Mesh.ARRAY_CUSTOM0] = Array(untyped[Mesh.ARRAY_CUSTOM0])
	var control := SurfaceTool.new()
	control.create_from_arrays(untyped)
	var loss := control.commit_to_arrays()[Mesh.ARRAY_CUSTOM0] == null
	var importer := ImporterMesh.new()
	var replay := SurfaceTool.new()
	var target := ArrayMesh.new()
	var ids := [tool.get_instance_id(), replay.get_instance_id(), importer.get_instance_id(), target.get_instance_id()]
	var transfer: bool = relay.call("transfer", tool, replay, importer, target, FLOAT_FORMAT)
	var geometry := _geometry(target)
	var text := geometry and _round_trip(target, ".tres")
	var binary := geometry and _round_trip(target, ".res")
	var rejected := true
	if relay.has_method("reject_invalid"):
		rejected = relay.call("reject_invalid", _tool())
		print("PACKED_MESH_SURFACES_NATIVE rejected=", rejected)
	var integral := _packed_integer_workflow(relay)
	tool = null
	replay = null
	importer = null
	target = null
	if relay.has_method("settle_managed_references"):
		relay.call("settle_managed_references")
	relay.free()
	var released := ids.all(func(id: int) -> bool: return not is_instance_id_valid(id))
	print("PACKED_MESH_SURFACES loss=", loss, " transfer=", transfer, " geometry=", geometry,
		" text=", text, " binary=", binary, " released=", released)
	var ok := loss and transfer and geometry and text and binary and released and rejected and integral
	print("PACKED_MESH_SURFACES_RESULT failures=", 0 if ok else 1)
	quit(0 if ok else 1)
