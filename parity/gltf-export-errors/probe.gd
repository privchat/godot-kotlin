extends SceneTree

const NODE_SCRIPT := "res://scripts/kotlin_gltf_extension.kt"
const TEXTURE_SCRIPT := "res://scripts/kotlin_gltf_image_export.kt"
const FORMAT := "Probe PNG"
const ERROR_ENV := "GODOT_KOTLIN_GLTF_EXPORT_ERROR"
const VALUES := [OK, ERR_INVALID_DATA, ERR_PRINTER_ON_FIRE, 4294967296, -4294967296, 4294967300, -4294967292, -1, 49]
const EXPECTED := [OK, ERR_INVALID_DATA, ERR_PRINTER_ON_FIRE, FAILED, FAILED, FAILED, FAILED, FAILED, FAILED]
const EXTRAS := {"keep": "native", "kotlin_export_enabled": false}

func _initialize() -> void:
	_probe.call_deferred()


func _attach(path: String) -> GLTFDocumentExtension:
	var script := load(path) as Script
	if script == null or not script.can_instantiate():
		return null
	var extension := GLTFDocumentExtension.new()
	extension.set_script(script)
	return extension


func _glb_json(bytes: PackedByteArray) -> Dictionary:
	if bytes.size() < 20 or bytes.slice(0, 4).get_string_from_ascii() != "glTF":
		return {}
	var end := 20 + bytes.decode_u32(12)
	if end > bytes.size():
		return {}
	var parsed: Variant = JSON.parse_string(bytes.slice(20, end).get_string_from_utf8())
	return parsed if parsed is Dictionary else {}


func _node_case(extension: GLTFDocumentExtension, value: int) -> Array:
	OS.set_environment(ERROR_ENV, str(value))
	var state := GLTFState.new()
	var root_node := Node3D.new()
	root_node.name = "GltfExportDomain"
	root_node.set_meta("extras", EXTRAS)
	var dictionary := {"name": "GltfExportDomain", "extras": EXTRAS.duplicate(true)}
	var code: int = extension.callv("_export_node", [state, GLTFNode.new(), dictionary, root_node])
	var result: Dictionary = dictionary["extras"]
	var staged := (result == EXTRAS if value != OK else
		result == {"keep": "native", "kotlin_export_enabled": true, "kotlin_export_marker": "GltfExportDomain"})
	var document := GLTFDocument.new()
	document.root_node_mode = GLTFDocument.ROOT_NODE_MODE_KEEP_ROOT
	var appended := document.append_from_scene(root_node, state)
	var raw := document.generate_buffer(state) if appended == OK else PackedByteArray()
	root_node.free()
	var product := _glb_json(raw)
	var nodes: Array = product.get("nodes", [])
	var consistent: bool = nodes.size() == 1 and nodes[0].get("extras") == result
	return [code, staged, consistent]


func _texture_state(document: GLTFDocument) -> GLTFState:
	document.image_format = FORMAT
	document.lossy_quality = 0.75
	document.fallback_image_format = "None"
	var state := GLTFState.new()
	var root_node := Node3D.new()
	root_node.name = "ImageCodecScene"
	var status := document.append_from_scene(root_node, state)
	root_node.free()
	if status != OK:
		return null
	var image := Image.create_from_data(2, 1, false, Image.FORMAT_RGBA8, PackedByteArray([9, 27, 65, 127, 130, 42, 111, 255]))
	var texture := ImageTexture.create_from_image(image)
	texture.resource_name = "proof"
	var gltf_texture := GLTFTexture.new()
	gltf_texture.src_image = 0
	state.images = [texture]
	state.textures = [gltf_texture]
	return state


func _texture_case(extension: GLTFDocumentExtension, value: int, output: String) -> Array:
	OS.set_environment(ERROR_ENV, str(value))
	var texture := GLTFTexture.new()
	texture.src_image = 0
	var dictionary := {"keep": 19}
	var direct: int = extension.callv("_serialize_texture_json", [GLTFState.new(), dictionary, texture, FORMAT])
	var staged := dictionary == ({"keep": 19, "source": 0} if value == OK else {"keep": 19})
	var document := GLTFDocument.new()
	var state := _texture_state(document)
	if state == null:
		return [direct, staged, false, -1, false]
	var data := document.generate_buffer(state)
	var writer := GLTFDocument.new()
	state = _texture_state(writer)
	var status := writer.write_to_filesystem(state, output) if state != null else ERR_INVALID_DATA
	var file_bytes := PackedByteArray()
	if FileAccess.file_exists(output):
		file_bytes = FileAccess.get_file_as_bytes(output)
		DirAccess.remove_absolute(output)
	return [direct, staged, data.size(), _texture_source(data), status, file_bytes.size(), _texture_source(file_bytes)]


func _texture_source(data: PackedByteArray) -> int:
	var textures: Array = _glb_json(data).get("textures", [])
	return int(textures[0].get("source", -1)) if textures.size() == 1 else -1


func _texture_ok(result: Array, status: int) -> bool:
	if result.size() != 7 or result[0] != status or not result[1]:
		return false
	if status == OK:
		return result[2] > 20 and result[3] == 0 and result[4] == OK and result[5] > 20 and result[6] == 0
	return result.slice(2) == [0, -1, FAILED, 0, -1]


func _probe() -> void:
	var node := _attach(NODE_SCRIPT)
	var texture := _attach(TEXTURE_SCRIPT)
	if node == null or texture == null:
		print("GLTF_EXPORT_ERROR_RESULT failures=1 mounted=false")
		quit(1)
		return
	var node_id := node.get_instance_id()
	var texture_id := texture.get_instance_id()
	GLTFDocument.register_gltf_document_extension(node, true)
	var node_results: Array = []
	for value: int in VALUES:
		node_results.append(_node_case(node, value))
	GLTFDocument.unregister_gltf_document_extension(node)
	GLTFDocument.register_gltf_document_extension(texture, true)
	var texture_results: Array = []
	var path := "user://gltf-export-error-%s.glb" % OS.get_process_id()
	for value: int in VALUES:
		texture_results.append(_texture_case(texture, value, path))
	texture_results.append(_texture_case(texture, OK, path))
	GLTFDocument.unregister_gltf_document_extension(texture)
	OS.unset_environment(ERROR_ENV)
	node = null
	texture = null
	var released := not is_instance_id_valid(node_id) and not is_instance_id_valid(texture_id)
	var passed: bool = released and not FileAccess.file_exists(path) and _texture_ok(texture_results[-1], OK)
	for index in range(VALUES.size()):
		passed = passed and node_results[index] == [EXPECTED[index], true, true]
		passed = passed and _texture_ok(texture_results[index], EXPECTED[index])
	print("GLTF_EXPORT_ERROR_NODE ", node_results)
	print("GLTF_EXPORT_ERROR_TEXTURE ", texture_results)
	print("GLTF_EXPORT_ERROR_RESULT failures=", 0 if passed else 1, " released=", released)
	quit(0 if passed else 1)
