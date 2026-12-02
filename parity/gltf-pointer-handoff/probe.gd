extends "res://gltf_animation_pointer_base.gd"

const FIXTURE := "@SCRIPT@"

func _probe() -> void:
	var script := load(FIXTURE) as Script
	if script == null or not script.can_instantiate():
		quit(1)
		return
	var extension := GLTFDocumentExtension.new()
	extension.set_script(script)
	var ext_id := extension.get_instance_id()
	var failures := 0
	var seen: Dictionary = {}
	GLTFDocument.register_gltf_document_extension(extension, true)
	for round_ in 2:
		var path := "res://pointer_%d.glb" % round_
		var result := _round_trip(true, path)
		var artifact: bool = FileAccess.file_exists(path) and result.get("exported", false)
		var imported: bool = result.get("imported", false) and result.get("sampled", false) and result.get("core", false)
		var refused: bool = result.get("unknown_refused", false)
		# The .NET reference explicitly disposes its own wrappers. Kotlin's typed
		# callback has already returned its ticket before this point.
		var ids: Variant = extension.call("release_pointer_mappings" if FIXTURE.ends_with(".cs") else "pointer_mapping_ids")
		var fresh: Array[int] = []
		if ids is Array:
			for id: int in ids:
				if not seen.has(id):
					fresh.append(id)
					seen[id] = true
		var released := fresh.size() == 2 and fresh.all(func(id: int) -> bool: return not is_instance_id_valid(id))
		var registered := is_instance_id_valid(ext_id)
		print("GLTF_POINTER_HANDOFF_ROUND round=", round_, " artifact=", artifact, " imported=", imported,
			" refused=", refused, " mappings=", fresh.size(), " released=", released, " registered=", registered)
		failures += int(not (artifact and imported and refused and released and registered))
	GLTFDocument.unregister_gltf_document_extension(extension)
	if extension.has_method("ReleaseManagedReference"):
		extension.call("ReleaseManagedReference")
	else:
		extension.call("release_pointer_mappings")
	extension = null
	var unregistered: bool = not is_instance_id_valid(ext_id) and _round_trip(false).get("stock", false)
	failures += int(not unregistered)
	print("GLTF_POINTER_HANDOFF_END unregistered=", unregistered)
	print("GLTF_POINTER_HANDOFF_RESULT failures=", failures)
	quit(1 if failures else 0)
