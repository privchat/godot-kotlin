extends SceneTree

class LocalRelay:
	extends Node

	func set_base(mesh: Mesh, index: int, material: Material) -> void:
		mesh.surface_set_material(index, material)

	func set_override(mesh: MeshInstance3D, index: int, material: Material) -> void:
		mesh.set_surface_override_material(index, material)

	func set_importer(mesh: ImporterMesh, index: int, material: Material) -> void:
		mesh.set_surface_material(index, material)

func _initialize() -> void:
	call_deferred("_run")

func _run() -> void:
	var relay: Node
	if "--stock" in OS.get_cmdline_user_args():
		relay = LocalRelay.new()
	else:
		var script := load("res://scripts/kotlin_surface_material_slots.kt")
		if script == null or not script.can_instantiate():
			quit(1)
			return
		relay = script.new()
	root.add_child(relay)
	var mesh := ArrayMesh.new()
	var importer := ImporterMesh.new()
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = PackedVector3Array([Vector3.ZERO, Vector3.RIGHT, Vector3.UP])
	for surface in range(2):
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		importer.add_surface(Mesh.PRIMITIVE_TRIANGLES, arrays)
	var a := MeshInstance3D.new()
	var b := MeshInstance3D.new()
	a.mesh = mesh
	b.mesh = mesh
	root.add_child(a)
	root.add_child(b)
	var base := StandardMaterial3D.new()
	var override := StandardMaterial3D.new()
	var imported := StandardMaterial3D.new()
	var unaffected := StandardMaterial3D.new()
	var ids := [base.get_instance_id(), override.get_instance_id(), imported.get_instance_id()]
	var changes := [0]
	mesh.changed.connect(func() -> void: changes[0] += 1)
	relay.call("set_base", mesh, 0, base)
	relay.call("set_base", mesh, 1, unaffected)
	relay.call("set_override", a, 0, override)
	relay.call("set_importer", importer, 0, imported)
	relay.call("set_importer", importer, 1, unaffected)
	var before := importer.get_mesh()
	var set_ok := a.get_active_material(0) == override and b.get_active_material(0) == base \
		and before.surface_get_material(0) == imported
	var bounds := true
	if relay.has_method("reject_overwide"):
		var refused: bool = relay.call("reject_overwide", mesh, a, importer, 0)
		var intact: bool = a.get_active_material(0) == override and b.get_active_material(0) == base \
			and importer.get_mesh() == before and importer.get_surface_material(0) == imported and changes[0] == 2
		bounds = refused and intact
		print("SURFACE_MATERIAL_SLOTS_NATIVE refused=", refused, " intact=", intact)
	relay.call("set_override", a, 0, null)
	var fallback := a.get_surface_override_material(0) == null and a.get_active_material(0) == base \
		and b.get_active_material(0) == base
	relay.call("set_base", mesh, 0, null)
	relay.call("set_importer", importer, 0, null)
	var after := importer.get_mesh()
	var cleared := mesh.surface_get_material(0) == null and a.get_active_material(0) == null \
		and b.get_active_material(0) == null and importer.get_surface_material(0) == null
	var rebuilt := after != before and after == importer.get_mesh() and after.get_surface_count() == 2 \
		and before.surface_get_material(0) == imported and after.surface_get_material(0) == null
	var preserved: bool = mesh.get_surface_count() == 2 and mesh.surface_get_arrays(1)[Mesh.ARRAY_VERTEX] == arrays[Mesh.ARRAY_VERTEX] \
		and a.get_active_material(1) == unaffected and b.get_active_material(1) == unaffected \
		and after.surface_get_material(1) == unaffected
	var signaled: bool = changes[0] == 3
	var save_ok := _roundtrip(mesh, after)
	before = null
	base = null
	override = null
	imported = null
	if relay.has_method("settle_managed_references"):
		relay.call("settle_managed_references")
	var released := false
	for frame in range(8):
		await process_frame
		released = not is_instance_id_valid(ids[0]) and not is_instance_id_valid(ids[1]) and not is_instance_id_valid(ids[2])
		if released:
			break
	var failures := 0 if set_ok and fallback and cleared and rebuilt and preserved and signaled and save_ok and released and bounds else 1
	print("SURFACE_MATERIAL_SLOTS set=", set_ok, " fallback=", fallback, " cleared=", cleared, " rebuilt=", rebuilt,
		" preserved=", preserved, " signaled=", signaled, " saved=", save_ok, " released=", released)
	print("SURFACE_MATERIAL_SLOTS_RESULT failures=", failures)
	quit(failures)

func _roundtrip(base: ArrayMesh, imported: ArrayMesh) -> bool:
	for extension in ["tres", "res"]:
		for slot in [base, imported]:
			var address: String = "user://surface-material-probe." + extension
			if ResourceSaver.save(slot, address) != OK:
				return false
			var copy := ResourceLoader.load(address, "", ResourceLoader.CACHE_MODE_IGNORE) as ArrayMesh
			DirAccess.remove_absolute(address)
			if copy == null or copy.get_surface_count() != 2 or copy.surface_get_material(0) != null \
					or copy.surface_get_material(1) == null:
				return false
	return true
