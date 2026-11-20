extends SceneTree

func _initialize() -> void:
	call_deferred("_probe")

func _probe() -> void:
	var extension := GLTFDocumentExtension.new()
	extension.set_script(load("res://scripts/kotlin_gltf_extension.kt"))
	var id := extension.get_instance_id()
	if not extension.has_method("kotlin_image_decode_witness"):
		extension = null
		print("GLTF_IMAGE_DECODER available=false")
		quit(1)
		return

	var fixture := PackedByteArray([75, 84, 76, 78, 255, 4, 5, 255, 0, 19, 250, 127])
	var fallback_image := Image.create(1, 1, false, Image.FORMAT_RGBA8)
	fallback_image.fill(Color.GREEN)
	var png := fallback_image.save_png_to_buffer()
	var decoded := true
	var wrong_signature := true
	var wrong_mime := true
	var unregistered := true
	for round in range(2):
		GLTFDocument.register_gltf_document_extension(extension, true)
		decoded = decoded and _import_image("image/x-kotlin-rgba8", fixture) == Vector2i(2, 1)
		var witness := "%d/%d:255,4,5,255,0,19,250,127" % [round + 1, round + 1]
		decoded = decoded and extension.call("kotlin_image_decode_witness") == witness
		wrong_signature = wrong_signature and _import_image("image/x-kotlin-rgba8", png) == Vector2i(1, 1) 			and extension.call("kotlin_image_decode_witness") == witness
		wrong_mime = wrong_mime and _import_image("image/png", png) == Vector2i(1, 1) 			and extension.call("kotlin_image_decode_witness") == witness
		GLTFDocument.unregister_gltf_document_extension(extension)
		unregistered = unregistered and _import_image("image/x-kotlin-rgba8", png) == Vector2i(1, 1) 			and extension.call("kotlin_image_decode_witness") == witness
	if extension.has_method("ReleaseManagedReference"):
		extension.call("ReleaseManagedReference")
	extension = null
	var released := not is_instance_id_valid(id)
	print("GLTF_IMAGE_DECODER exact=", decoded, " wrong_signature=", wrong_signature, " wrong_mime=", wrong_mime,
		" unregistered=", unregistered, " released=", released)
	quit(0 if decoded and wrong_signature and wrong_mime and unregistered and released else 1)

func _import_image(mime: String, raw: PackedByteArray) -> Vector2i:
	var json := {
		"asset": {"version": "2.0"},
		"scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"name": "ImageDecodeFixture"}],
		"extensionsUsed": ["EXT_kotlin_probe"],
		"images": [{"name": "FixturePixels", "uri": "data:%s;base64,%s" % [mime, Marshalls.raw_to_base64(raw)]}],
	}
	var doc := GLTFDocument.new()
	var state := GLTFState.new()
	if doc.append_from_buffer(JSON.stringify(json).to_utf8_buffer(), "res://image-decoder.gltf", state) != OK:
		return Vector2i.ZERO
	var images := state.get_images()
	if images.size() != 1 or images[0] == null:
		return Vector2i.ZERO
	return Vector2i(images[0].get_width(), images[0].get_height())
