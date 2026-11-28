extends SceneTree

const EXTENSION := "res://scripts/kotlin_gltf_export_conversion.kt"
const ORIGINAL := Vector3(1, 2, 3)
const FINAL := Vector3(11, 22, 33)

func _initialize() -> void:
	_probe.call_deferred()

func _round_trip(bytes: PackedByteArray, expected: Vector3, refs: Array[WeakRef]) -> bool:
	if bytes.size() < 12 or bytes.slice(0, 4).get_string_from_ascii() != "glTF":
		return false
	var document := GLTFDocument.new()
	var imported := GLTFState.new()
	if document.append_from_buffer(bytes, "", imported) != OK:
		return false
	var restored := document.generate_scene(imported) as Node3D
	if restored == null:
		return false
	var anchor := restored.find_child("ConversionAnchor", true, false) as Node3D
	var neighbor := restored.find_child("StockNeighbor", true, false) as MeshInstance3D
	var good := anchor != null and anchor.position == expected and neighbor != null \
		and neighbor.position == Vector3(4, 5, 6) and neighbor.mesh != null
	refs.append(weakref(restored))
	restored.free()
	return good

func _export(to_file: bool, enabled: bool, refs: Array[WeakRef]) -> bool:
	var document := GLTFDocument.new()
	document.root_node_mode = GLTFDocument.ROOT_NODE_MODE_KEEP_ROOT
	var state := GLTFState.new()
	var root := Node3D.new()
	root.name = "ExportRoot"
	var anchor := Node3D.new()
	anchor.name = "ConversionAnchor"
	anchor.position = ORIGINAL
	root.add_child(anchor)
	anchor.owner = root
	var neighbor := MeshInstance3D.new()
	neighbor.mesh = BoxMesh.new()
	neighbor.name = "StockNeighbor"
	neighbor.position = Vector3(4, 5, 6)
	root.add_child(neighbor)
	neighbor.owner = root
	refs.append(weakref(root))
	var appended := document.append_from_scene(root, state) == OK
	var post_applied := false
	for node: GLTFNode in state.get_nodes():
		refs.append(weakref(node))
		if node.original_name == "ConversionAnchor":
			post_applied = node.position == (Vector3(11, 22, 3) if enabled else ORIGINAL)
	var bytes := PackedByteArray()
	if appended and to_file:
		var path := "user://gltf-export-conversion-%s.glb" % OS.get_process_id()
		if document.write_to_filesystem(state, path) == OK:
			bytes = FileAccess.get_file_as_bytes(path)
		if FileAccess.file_exists(path) and DirAccess.remove_absolute(path) != OK:
			bytes.clear()
	elif appended:
		bytes = document.generate_buffer(state)
	var scene_unchanged := anchor.position == ORIGINAL and neighbor.position == Vector3(4, 5, 6)
	root.free()
	return post_applied and scene_unchanged and _round_trip(bytes, FINAL if enabled else ORIGINAL, refs)

func _probe() -> void:
	var script := load(EXTENSION) as Script
	if script == null or not script.can_instantiate():
		print("GLTF_EXPORT_CONVERSION_RESULT failures=1 mount=false")
		quit(1)
		return
	var extension := GLTFDocumentExtension.new()
	extension.set_script(script)
	var refs: Array[WeakRef] = [weakref(extension)]
	GLTFDocument.register_gltf_document_extension(extension, true)
	var buffer := _export(false, true, refs)
	GLTFDocument.unregister_gltf_document_extension(extension)
	var stock := _export(false, false, refs)
	GLTFDocument.register_gltf_document_extension(extension, true)
	var file := _export(true, true, refs)
	GLTFDocument.unregister_gltf_document_extension(extension)
	if EXTENSION.ends_with(".cs"):
		extension.call("dispose_reference")
	extension = null
	if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
		var gc := Node.new()
		gc.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _frame in range(3):
			gc.call("CollectWrappers")
			await process_frame
		gc.free()
	await process_frame
	var released := refs.size() == 16
	for reference in refs:
		released = released and reference.get_ref() == null
	print("GLTF_EXPORT_CONVERSION_SHARED buffer=", buffer, " stock=", stock, " file=", file, " released=", released)
	var passed := buffer and stock and file and released
	print("GLTF_EXPORT_CONVERSION_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
