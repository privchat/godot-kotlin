extends SceneTree

func _initialize() -> void:
	call_deferred("_probe")

func _probe() -> void:
	var extension := GLTFDocumentExtension.new()
	extension.set_script(load("res://scripts/kotlin_gltf_extension.kt"))
	var extension_id := extension.get_instance_id()
	var extension_name := "EXT_kotlin_probe"
	var absent_before := not GLTFDocument.get_supported_gltf_extensions().has(extension_name)
	var input := {
		"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}],
		"extensionsUsed": [extension_name], "extensionsRequired": [extension_name],
		"nodes": [{"name": "RequiredExtension"}],
	}
	var listed := true
	var imported := true
	var unregistered := true
	for cycle in range(2):
		GLTFDocument.register_gltf_document_extension(extension, true)
		var extensions := GLTFDocument.get_supported_gltf_extensions()
		listed = extensions.count(extension_name) == 1 and listed
		imported = _import_required(input) and imported
		GLTFDocument.unregister_gltf_document_extension(extension)
		unregistered = not GLTFDocument.get_supported_gltf_extensions().has(extension_name) and unregistered
	if extension.has_method("ReleaseManagedReference"):
		extension.call("ReleaseManagedReference")
	extension = null
	var released := not is_instance_id_valid(extension_id)
	print("GLTF_SUPPORTED absent_before=", absent_before, " listed=", listed,
		" required_import=", imported, " unregistered=", unregistered, " released=", released)
	quit(0 if absent_before and listed and imported and unregistered and released else 1)

func _import_required(input: Dictionary) -> bool:
	var state := GLTFState.new()
	var document := GLTFDocument.new()
	if document.append_from_buffer(JSON.stringify(input).to_utf8_buffer(), "res://fixture.gltf", state) != OK:
		return false
	var node := document.generate_scene(state)
	if node == null:
		return false
	var matched := node.name == &"RequiredExtension" or node.has_node("RequiredExtension")
	node.free()
	return matched
