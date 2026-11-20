extends SceneTree

func _initialize() -> void:
	call_deferred("_probe")

func _probe() -> void:
	var extension := GLTFDocumentExtension.new()
	extension.set_script(load("res://scripts/kotlin_gltf_extension.kt"))
	var extension_id := extension.get_instance_id()
	var committed := true
	var cancelled := true
	var invalid := true
	var oversized := true
	var gated := true
	var unregistered := true
	for cycle in range(2):
		GLTFDocument.register_gltf_document_extension(extension, true)
		var extras := _read_export("GltfExportSuccess")
		committed = committed and (
			extras.get("kotlin_export_marker") == "GltfExportSuccess"
			and extras.get("kotlin_export_enabled") == true
			and extras.get("keep") == "native"
			and not extras.has("late_write")
		)
		cancelled = cancelled and _unchanged(_read_export("GltfExportCancelled"))
		invalid = invalid and _unchanged(_read_export("GltfExportInvalid"))
		oversized = oversized and _unchanged(_read_export("GltfExportTooMany"))
		gated = gated and _unchanged(_read_export("OutsideScope"))
		GLTFDocument.unregister_gltf_document_extension(extension)
		unregistered = unregistered and _unchanged(_read_export("GltfExportSuccess"))
	if extension.has_method("ReleaseManagedReference"):
		extension.call("ReleaseManagedReference")
	extension = null
	var released := not is_instance_id_valid(extension_id)
	print("GLTF_NODE_EXPORT committed=", committed, " cancelled=", cancelled,
		" invalid_refused=", invalid, " oversized_refused=", oversized, " gated=", gated, " unregistered=", unregistered, " released=", released)
	quit(0 if committed and cancelled and invalid and oversized and gated and unregistered and released else 1)

func _unchanged(extras: Dictionary) -> bool:
	return extras == {"keep": "native", "kotlin_export_enabled": false}

func _read_export(name: String) -> Dictionary:
	var root := Node3D.new()
	root.name = name
	root.set_meta("extras", {"keep": "native", "kotlin_export_enabled": false})
	var state := GLTFState.new()
	var document := GLTFDocument.new()
	document.root_node_mode = GLTFDocument.ROOT_NODE_MODE_KEEP_ROOT
	var appended := document.append_from_scene(root, state)
	var binary := document.generate_buffer(state) if appended == OK else PackedByteArray()
	root.free()
	if binary.is_empty():
		return {}
	if name == "GltfExportSuccess":
		var hash := HashingContext.new()
		if hash.start(HashingContext.HASH_SHA256) != OK or hash.update(binary) != OK:
			return {}
		print("GLTF_NODE_EXPORT_GLB size=", binary.size(), " sha256=", hash.finish().hex_encode())
	var imported := GLTFState.new()
	var reader := GLTFDocument.new()
	if reader.append_from_buffer(binary, "res://fixture.glb", imported) != OK:
		return {}
	var nodes: Array = imported.json.get("nodes", [])
	for node: Dictionary in nodes:
		if node.get("name") == name:
			return node.get("extras", {})
	return {}
