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
	var imported := GLTFState.new()
	var reader := GLTFDocument.new()
	if reader.append_from_buffer(binary, "res://fixture.glb", imported) != OK:
		return {}
	if name == "GltfExportSuccess" and not _record_artifact(binary, imported.json):
		return {}
	var nodes: Array = imported.json.get("nodes", [])
	for node: Dictionary in nodes:
		if node.get("name") == name:
			return node.get("extras", {})
	return {}


func _record_artifact(binary: PackedByteArray, data: Dictionary) -> bool:
	# This fixture only contains JSON. A new chunk would require another comparison.
	if binary.size() < 20 or binary.decode_u32(12) + 20 != binary.size():
		return false
	var raw_hash := HashingContext.new()
	if raw_hash.start(HashingContext.HASH_SHA256) != OK or raw_hash.update(binary) != OK:
		return false
	var normalized := data.duplicate(true)
	var asset: Dictionary = normalized.get("asset", {})
	var generator := String(asset.get("generator", ""))
	if not generator.ends_with("@" + Engine.get_version_info().hash):
		return false
	asset.erase("generator")
	print("GLTF_NODE_EXPORT_GLB size=", binary.size(), " sha256=", raw_hash.finish().hex_encode(),
		" generator=", generator)
	print("GLTF_NODE_EXPORT_DATA sha256=", JSON.stringify(normalized, "", true, true).sha256_text())
	return true
