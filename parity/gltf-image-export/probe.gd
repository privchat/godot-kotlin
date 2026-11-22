extends SceneTree

const SCRIPT := "res://scripts/kotlin_gltf_image_export.kt"
const FORMAT := "Probe PNG"
const RAW := [9, 27, 65, 127, 130, 42, 111, 255]

func _initialize() -> void:
	_probe.call_deferred()

func _new_image() -> Image:
	return Image.create_from_data(2, 1, false, Image.FORMAT_RGBA8, PackedByteArray(RAW))

func _prepare(doc: GLTFDocument, state: GLTFState, format: String) -> bool:
	doc.image_format = format
	doc.lossy_quality = 0.75
	doc.fallback_image_format = "None"
	var root := Node3D.new()
	root.name = "ImageCodecScene"
	var code := doc.append_from_scene(root, state)
	root.free()
	if code != OK:
		return false
	var texture := ImageTexture.create_from_image(_new_image())
	texture.resource_name = "proof"
	var gltf_texture := GLTFTexture.new()
	gltf_texture.src_image = 0
	state.images = [texture]
	state.textures = [gltf_texture]
	return true

func _same_pixels(state: GLTFState) -> bool:
	var images := state.get_images()
	if images.size() != 1 or images[0] == null:
		return false
	var source := images[0].get_image()
	return source != null and source.get_size() == Vector2i(2, 1) and source.get_data() == PackedByteArray(RAW)

func _linked(state: GLTFState) -> bool:
	var textures: Array = state.json.get("textures", [])
	return textures.size() == 1 and textures[0].get("source") == 0

func _embedded(format: String) -> bool:
	var document := GLTFDocument.new()
	var state := GLTFState.new()
	if not _prepare(document, state, format):
		return false
	var data := document.generate_buffer(state)
	if data.size() < 20 or data.slice(0, 4).get_string_from_ascii() != "glTF":
		return false
	var read := GLTFState.new()
	if GLTFDocument.new().append_from_buffer(data, "res://proof.glb", read) != OK:
		return false
	var images: Array = read.json.get("images", [])
	return (images.size() == 1 and images[0].get("mimeType") == "image/png"
		and images[0].has("bufferView") and _linked(read) and _same_pixels(read))

func _external(cycle: int) -> bool:
	var folder := "user://gltf-image-export-%d-%d" % [OS.get_process_id(), cycle]
	if DirAccess.make_dir_recursive_absolute(folder) != OK:
		return false
	var document := GLTFDocument.new()
	var state := GLTFState.new()
	var path := folder + "/proof.gltf"
	var good := false
	if _prepare(document, state, FORMAT) and document.write_to_filesystem(state, path) == OK:
		var png := Image.load_from_file(folder + "/textures/proof.png")
		var loaded := GLTFState.new()
		if GLTFDocument.new().append_from_file(path, loaded) == OK:
			var images: Array = loaded.json.get("images", [])
			good = (images.size() == 1 and String(images[0].get("uri", "")).uri_decode() == "textures/proof.png"
				and png != null and png.get_data() == PackedByteArray(RAW) and _linked(loaded) and _same_pixels(loaded))
	for file in DirAccess.get_files_at(folder + "/textures"):
		DirAccess.remove_absolute(folder + "/textures/" + file)
	DirAccess.remove_absolute(folder + "/textures")
	for file in DirAccess.get_files_at(folder):
		DirAccess.remove_absolute(folder + "/" + file)
	return DirAccess.remove_absolute(folder) == OK and good

func _refusals(extension: GLTFDocumentExtension) -> bool:
	extension.call("configure_bad_reply")
	var state := GLTFState.new()
	var image := _new_image()
	var image_metadata := {"name": "proof", "keep": 17}
	var rejected: Variant = extension.callv("_serialize_image_to_bytes", [state, image, image_metadata, FORMAT, 0.75])
	var image_refused: bool = rejected is PackedByteArray and rejected.is_empty() and image_metadata == {"name": "proof", "keep": 17}
	var texture := GLTFTexture.new()
	texture.src_image = 0
	var texture_metadata := {"keep": 19}
	var texture_refused: bool = (extension.callv("_serialize_texture_json", [state, texture_metadata, texture, FORMAT])
		== ERR_INVALID_DATA and texture_metadata == {"keep": 19})
	print("GLTF_IMAGE_EXPORT_REFUSAL mime=", image_refused, " texture=", texture_refused)
	return image_refused and texture_refused

func _probe() -> void:
	var script := load(SCRIPT) as Script
	if script == null or not script.can_instantiate():
		print("GLTF_IMAGE_EXPORT_RESULT failures=1 mount=false")
		quit(1)
		return
	var extension := GLTFDocumentExtension.new()
	extension.set_script(script)
	var extension_id := extension.get_instance_id()
	var embedded := true
	var external := true
	var fallback := true
	var unregistered := true
	for cycle in range(2):
		GLTFDocument.register_gltf_document_extension(extension, true)
		embedded = _embedded(FORMAT) and embedded
		external = _external(cycle) and external
		fallback = _embedded("PNG") and fallback
		GLTFDocument.unregister_gltf_document_extension(extension)
		unregistered = _embedded("PNG") and unregistered
	var refused := _refusals(extension) if SCRIPT.ends_with(".kt") else true
	if extension.has_method("ReleaseManagedReference"):
		extension.call("ReleaseManagedReference")
	extension = null
	var released := not is_instance_id_valid(extension_id)
	var passed := embedded and external and fallback and unregistered and refused and released
	print("GLTF_IMAGE_EXPORT_WORKFLOW embedded=", embedded, " external=", external, " fallback=", fallback,
		" unregistered=", unregistered, " released=", released)
	print("GLTF_IMAGE_EXPORT_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
