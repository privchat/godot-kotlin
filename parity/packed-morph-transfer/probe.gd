extends SceneTree

class LocalRelay:
	extends Node

	func transfer(source: ArrayMesh, target: ArrayMesh) -> bool:
		var shapes := source.surface_get_blend_shape_arrays(0)
		var server_shapes := RenderingServer.mesh_surface_get_blend_shape_arrays(source.get_rid(), 0)
		var importer := ImporterMesh.from_mesh(source)
		var imported := [importer.get_surface_blend_shape_arrays(0, 0), importer.get_surface_blend_shape_arrays(0, 1)]
		if shapes != server_shapes or shapes != imported:
			return false
		var base := source.surface_get_arrays(0)
		var flags := source.surface_get_format(0)
		for shape in range(2):
			target.add_blend_shape(source.get_blend_shape_name(shape))
		importer.clear()
		source.clear_surfaces()
		target.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, base, shapes, {}, flags)
		return target.surface_get_blend_shape_arrays(0) == shapes

const BASE := [Vector3.ZERO, Vector3(2, 0, 0), Vector3(0, 2, 0)]
const TALL := [Vector3.ZERO, Vector3(2, 0, 0), Vector3(0, 3, 0)]
const RAISED := [Vector3(0, 0, 2), Vector3(2, 0, 2), Vector3(0, 2, 2)]

func _initialize() -> void:
	call_deferred("_run")

func _slots(vertices: Array, base: bool) -> Array:
	var slots := []
	slots.resize(Mesh.ARRAY_MAX)
	slots[Mesh.ARRAY_VERTEX] = PackedVector3Array(vertices)
	slots[Mesh.ARRAY_NORMAL] = PackedVector3Array([Vector3.BACK, Vector3.BACK, Vector3.BACK])
	slots[Mesh.ARRAY_TANGENT] = PackedFloat32Array([1, 0, 0, 1, 1, 0, 0, 1, 1, 0, 0, 1])
	if base:
		slots[Mesh.ARRAY_INDEX] = PackedInt32Array([0, 1, 2])
	return slots

func _source() -> ArrayMesh:
	var mesh := ArrayMesh.new()
	mesh.add_blend_shape(&"Tall")
	mesh.add_blend_shape(&"Raised")
	var shapes: Array[Array] = [_slots(TALL, false), _slots(RAISED, false)]
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, _slots(BASE, true), shapes)
	return mesh

func _verify_mesh(mesh: ArrayMesh) -> bool:
	if mesh == null or mesh.get_surface_count() != 1 or mesh.get_blend_shape_count() != 2:
		return false
	var base := mesh.surface_get_arrays(0)
	var shapes := mesh.surface_get_blend_shape_arrays(0)
	if shapes.size() != 2 or shapes[0].size() != Mesh.ARRAY_MAX or shapes[1].size() != Mesh.ARRAY_MAX:
		return false
	return mesh.get_blend_shape_name(0) == &"Tall" and mesh.get_blend_shape_name(1) == &"Raised" \
		and base[Mesh.ARRAY_VERTEX] == PackedVector3Array(BASE) and base[Mesh.ARRAY_INDEX] == PackedInt32Array([0, 1, 2]) \
		and shapes[0][Mesh.ARRAY_VERTEX] == PackedVector3Array(TALL) \
		and shapes[1][Mesh.ARRAY_VERTEX] == PackedVector3Array(RAISED) \
		and shapes[0][Mesh.ARRAY_NORMAL] is PackedVector3Array and shapes[1][Mesh.ARRAY_TANGENT] is PackedFloat32Array \
		and shapes[0][Mesh.ARRAY_INDEX] == null and shapes[1][Mesh.ARRAY_INDEX] == null

func _round_trip(mesh: ArrayMesh, extension: String) -> bool:
	var path := "user://packed-morph-transfer" + extension
	var saved := ResourceSaver.save(mesh, path) == OK
	var loaded := ResourceLoader.load(path, "ArrayMesh", ResourceLoader.CACHE_MODE_IGNORE) as ArrayMesh if saved else null
	var valid := _verify_mesh(loaded)
	DirAccess.remove_absolute(path)
	return valid

func _run() -> void:
	var relay: Node
	if "--stock" in OS.get_cmdline_user_args():
		relay = LocalRelay.new()
	else:
		var script := load("res://scripts/kotlin_packed_morph_transfer.kt")
		if script == null or not script.can_instantiate():
			quit(1)
			return
		relay = script.new()
	root.add_child(relay)
	var source := _source()
	var target := ArrayMesh.new()
	var ids := [source.get_instance_id(), target.get_instance_id()]
	var input := _verify_mesh(source)
	var rejected := true
	if relay.has_method("reject_overwide"):
		rejected = relay.call("reject_overwide", source) and _verify_mesh(source)
		print("PACKED_MORPH_TRANSFER_NATIVE rejected=", rejected)
	var transferred: bool = relay.call("transfer", source, target)
	var geometry := _verify_mesh(target) and source.get_surface_count() == 0
	var text := _round_trip(target, ".tres")
	var binary := _round_trip(target, ".res")
	source = null
	target = null
	if relay.has_method("settle_managed_references"):
		relay.call("settle_managed_references")
	var released := ids.all(func(id: int) -> bool: return not is_instance_id_valid(id))
	relay.free()
	print("PACKED_MORPH_TRANSFER input=", input, " transferred=", transferred, " geometry=", geometry,
		" text=", text, " binary=", binary, " released=", released)
	var ok := rejected and input and transferred and geometry and text and binary and released
	print("PACKED_MORPH_TRANSFER_RESULT failures=", 0 if ok else 1)
	quit(0 if ok else 1)
