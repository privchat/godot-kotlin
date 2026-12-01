extends SceneTree

const SCRIPT := "res://scripts/kotlin_gltf_error_edges.kt"
const STAGE := "GODOT_KOTLIN_GLTF_EDGE_STAGE"
const CODE := "GODOT_KOTLIN_GLTF_EDGE_CODE"
const REACHED := "GODOT_KOTLIN_GLTF_EDGE_REACHED"
const SERIALIZED := "GODOT_KOTLIN_GLTF_EDGE_SERIALIZED"
const IMPORT := ["import_preflight", "parse_node_extensions", "parse_image_data", "parse_texture_json",
	"import_pre_generate", "import_node", "import_post"]
const INVALID := [-4294967296, 4294967296, -4294967292, 4294967300, -1, 49]
const RAW := [9, 27, 65, 127, 130, 42, 111, 255]

func _initialize() -> void:
	_probe.call_deferred()

func _new_image() -> Image:
	return Image.create_from_data(2, 1, false, Image.FORMAT_RGBA8, PackedByteArray(RAW))

func _input() -> PackedByteArray:
	return JSON.stringify({
		"asset": {"version": "2.0"},
		"scene": 0, "scenes": [{"nodes": [0]}],
		"nodes": [{"name": "ErrorEdge", "extensions": {"EXT_kotlin_error_edge": {"value": true}}}],
		"extensionsUsed": ["EXT_kotlin_error_edge"],
		"images": [{"uri": "data:image/png;base64," + Marshalls.raw_to_base64(_new_image().save_png_to_buffer())}],
		"textures": [{"source": 0}],
	}).to_utf8_buffer()

func _arm(stage: String, requested: int) -> void:
	OS.set_environment(STAGE, stage)
	OS.set_environment(CODE, str(requested))
	OS.unset_environment(REACHED)
	OS.unset_environment(SERIALIZED)

func _call(extension: GLTFDocumentExtension, stage: String) -> int:
	var state := GLTFState.new()
	var node := Node3D.new()
	var args: Array
	match stage:
		"import_preflight":
			args = [state, PackedStringArray(["EXT_kotlin_error_edge"])]
		"parse_node_extensions":
			args = [state, GLTFNode.new(), {"EXT_kotlin_error_edge": {"value": true}}]
		"parse_texture_json":
			args = [state, {"source": 0}, GLTFTexture.new()]
		"parse_image_data":
			args = [state, _new_image().save_png_to_buffer(), "image/png", Image.new()]
		"import_node":
			args = [state, GLTFNode.new(), {}, node]
		"import_post", "export_preflight":
			args = [state, node]
		"save_image_at_path":
			var path := "user://gltf-error-edge-direct-%d.png" % OS.get_process_id()
			args = [state, _new_image(), path, "EdgePNG", 0.75]
		_:
			args = [state]
	var result: Variant = extension.callv("_" + stage, args)
	node.free()
	if stage == "save_image_at_path" and FileAccess.file_exists(args[2]):
		if DirAccess.remove_absolute(args[2]) != OK:
			return -1
	return int(result) if result is int else -1

func _import_workflow() -> bool:
	var document := GLTFDocument.new()
	var state := GLTFState.new()
	if document.append_from_buffer(_input(), "res://gltf-error-edges.gltf", state) != OK:
		return false
	var scene := document.generate_scene(state)
	var good := scene != null
	if scene != null:
		scene.free()
	var images := state.get_images()
	var textures := state.get_textures()
	return good and images.size() == 1 and images[0] != null and images[0].get_image().get_data() == PackedByteArray(RAW) \
		and textures.size() == 1 and textures[0].src_image == 0

func _export_workflow(stage: String, expected: int) -> bool:
	var document := GLTFDocument.new()
	var state := GLTFState.new()
	var root := Node3D.new()
	root.name = "ErrorEdge"
	var external := stage == "save_image_at_path"
	if external:
		document.image_format = "EdgePNG"
		document.fallback_image_format = "None"
	var append := document.append_from_scene(root, state)
	root.free()
	if append != OK:
		return false
	var good := false
	if external:
		var folder := "user://gltf-error-edges-%d" % OS.get_process_id()
		if DirAccess.make_dir_recursive_absolute(folder) != OK:
			return false
		var texture := ImageTexture.create_from_image(_new_image())
		texture.resource_name = "probe"
		var gltf_texture := GLTFTexture.new()
		gltf_texture.src_image = 0
		state.images = [texture]
		state.textures = [gltf_texture]
		var path := folder + "/probe.gltf"
		var png_path := folder + "/textures/probe.png"
		var write := document.write_to_filesystem(state, path)
		var image := Image.load_from_file(png_path) if FileAccess.file_exists(png_path) else null
		good = write == OK and FileAccess.file_exists(path) and (
			(image != null and image.get_data() == PackedByteArray(RAW)) if expected == OK else image == null)
		for name in DirAccess.get_files_at(folder + "/textures"):
			DirAccess.remove_absolute(folder + "/textures/" + name)
		if DirAccess.dir_exists_absolute(folder + "/textures"):
			DirAccess.remove_absolute(folder + "/textures")
		for name in DirAccess.get_files_at(folder):
			DirAccess.remove_absolute(folder + "/" + name)
		good = DirAccess.remove_absolute(folder) == OK and good
	else:
		var path := "user://gltf-error-edges-%d.glb" % OS.get_process_id()
		var buffer := document.generate_buffer(state)
		var write := document.write_to_filesystem(state, path)
		var file := FileAccess.file_exists(path)
		if stage == "export_post" and expected != OK:
			good = buffer.is_empty() and write == expected and not file
		else:
			good = buffer.size() >= 12 and buffer.slice(0, 4).get_string_from_ascii() == "glTF" and write == OK and file
		if file:
			good = DirAccess.remove_absolute(path) == OK and good
		if stage == "export_preflight":
			good = good and (OS.get_environment(SERIALIZED) == "true") == (expected == OK)
	return good

func _probe() -> void:
	var script := load(SCRIPT) as Script
	if script == null or not script.can_instantiate():
		print("GLTF_ERROR_EDGE_RESULT failures=1 mounted=false")
		quit(1)
		return
	var extension := GLTFDocumentExtension.new()
	extension.set_script(script)
	var id := extension.get_instance_id()
	var failures := 0
	GLTFDocument.register_gltf_document_extension(extension, true)
	for stage: String in IMPORT + ["export_preflight", "export_post", "save_image_at_path"]:
		for requested: int in [OK, ERR_INVALID_DATA, ERR_PRINTER_ON_FIRE] + INVALID:
			var expected := FAILED if requested in INVALID else requested
			_arm(stage, requested)
			var direct := _call(extension, stage)
			_arm(stage, requested)
			var workflow := _import_workflow() if stage in IMPORT else _export_workflow(stage, expected)
			var dispatched := OS.get_environment(REACHED) == stage
			if direct != expected or not dispatched or not workflow:
				failures += 1
			print("GLTF_ERROR_EDGE stage=", stage, " input=", requested, " returned=", direct,
				" dispatched=", dispatched, " workflow=", workflow)
	GLTFDocument.unregister_gltf_document_extension(extension)
	_arm("export_post", 4294967296)
	var stock := _export_workflow("stock", OK) and OS.get_environment(REACHED).is_empty()
	for key in [STAGE, CODE, REACHED, SERIALIZED]:
		OS.unset_environment(key)
	extension = null
	await process_frame
	var released := not is_instance_id_valid(id)
	if not stock or not released:
		failures += 1
	print("GLTF_ERROR_EDGE_RESULT failures=", failures, " stock=", stock, " released=", released)
	quit(0 if failures == 0 else 1)
