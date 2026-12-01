extends SceneTree

const IMPORT_SCRIPT := "res://scripts/kotlin_gltf_import_policy.kt"
const EXPORT_SCRIPT := "res://scripts/kotlin_gltf_export_conversion.kt"
const IMPORT_ERROR := "GODOT_KOTLIN_GLTF_IMPORT_PARSE_ERROR"
const CONVERT_ERROR := "GODOT_KOTLIN_GLTF_EXPORT_CONVERT_ERROR"
const SERIALIZE_ERROR := "GODOT_KOTLIN_GLTF_EXPORT_PRESERIALIZE_ERROR"
const INVALID_CODES := [-4294967296, 4294967296, -4294967292, 4294967300, -1, 49]
const IMPORT_DATA := '{"asset":{"version":"2.0"},"scene":0,"scenes":[{"nodes":[0]}],"nodes":[{"name":"SourceAsset"}]}'

func _initialize() -> void:
	_probe.call_deferred()

func _extension(path: String) -> GLTFDocumentExtension:
	var script := load(path) as Script
	if script == null or not script.can_instantiate():
		return null
	var extension := GLTFDocumentExtension.new()
	extension.set_script(script)
	return extension

func _import_result(code: int, from_file: bool) -> int:
	var document := GLTFDocument.new()
	var state := GLTFState.new()
	OS.set_environment(IMPORT_ERROR, str(code))
	var result: int
	if from_file:
		var path := "user://gltf-stage-errors-%d.gltf" % OS.get_process_id()
		var file := FileAccess.open(path, FileAccess.WRITE)
		if file == null:
			OS.unset_environment(IMPORT_ERROR)
			return -1
		file.store_string(IMPORT_DATA)
		file.close()
		result = document.append_from_file(path, state)
		if DirAccess.remove_absolute(path) != OK:
			result = -1
	else:
		result = document.append_from_buffer(IMPORT_DATA.to_utf8_buffer(), "", state)
	OS.unset_environment(IMPORT_ERROR)
	return result

func _export_result(which: String, code: int, to_file: bool, extension: GLTFDocumentExtension = null) -> Array:
	var root := Node3D.new()
	root.name = "ExportRoot"
	var anchor := Node3D.new()
	anchor.name = "ConversionAnchor"
	anchor.position = Vector3(1, 2, 3)
	root.add_child(anchor)
	anchor.owner = root
	var document := GLTFDocument.new()
	document.root_node_mode = GLTFDocument.ROOT_NODE_MODE_KEEP_ROOT
	var state := GLTFState.new()
	OS.set_environment(which, str(code))
	var callback_result := -1
	if extension != null:
		callback_result = extension.call("_export_post_convert", state, root) if which == CONVERT_ERROR \
			else extension.call("_export_preserialize", state)
	var append_result := document.append_from_scene(root, state)
	var write_result := -1
	var size := 0
	if append_result == OK and to_file:
		var path := "user://gltf-stage-errors-%d.glb" % OS.get_process_id()
		write_result = document.write_to_filesystem(state, path)
		if FileAccess.file_exists(path):
			size = FileAccess.get_file_as_bytes(path).size()
			if DirAccess.remove_absolute(path) != OK:
				size = -1
	elif append_result == OK:
		size = document.generate_buffer(state).size()
	OS.unset_environment(which)
	var source_intact := anchor.position == Vector3(1, 2, 3)
	root.free()
	return [append_result, write_result, size, source_intact, callback_result]

func _valid_export(result: Array, to_file: bool, callback_result: int) -> bool:
	return result[0] == OK and result[1] == (OK if to_file else -1) and result[2] > 0 \
		and result[3] and result[4] == callback_result

func _probe() -> void:
	var importer := _extension(IMPORT_SCRIPT)
	var exporter := _extension(EXPORT_SCRIPT)
	if importer == null or exporter == null:
		print("GLTF_STAGE_ERRORS failures=1 mount=false")
		quit(1)
		return
	var import_ref: WeakRef = weakref(importer)
	var export_ref: WeakRef = weakref(exporter)
	var failures := 0
	GLTFDocument.register_gltf_document_extension(importer, true)
	for code: int in [OK, ERR_INVALID_DATA, ERR_PRINTER_ON_FIRE] + INVALID_CODES:
		var expected := FAILED if INVALID_CODES.has(code) else code
		var buffer := _import_result(code, false)
		var file := _import_result(code, true)
		print("GLTF_STAGE_IMPORT code=", code, " buffer=", buffer, " file=", file)
		if buffer != expected or file != expected:
			failures += 1
	GLTFDocument.unregister_gltf_document_extension(importer)
	var stock_import := _import_result(4294967296, false) == OK
	GLTFDocument.register_gltf_document_extension(exporter, true)
	for code: int in [OK, ERR_INVALID_DATA, ERR_PRINTER_ON_FIRE] + INVALID_CODES:
		var expected := FAILED if INVALID_CODES.has(code) else code
		var converted := _export_result(CONVERT_ERROR, code, false, exporter)
		var buffer := _export_result(SERIALIZE_ERROR, code, false, exporter)
		var file := _export_result(SERIALIZE_ERROR, code, true, exporter)
		print("GLTF_STAGE_EXPORT code=", code, " converted=", converted, " buffer=", buffer, " file=", file)
		if not (_valid_export(converted, false, expected) and _valid_export(buffer, false, expected)
				and _valid_export(file, true, expected)):
			failures += 1
	GLTFDocument.unregister_gltf_document_extension(exporter)
	var stock_export := _export_result(SERIALIZE_ERROR, 4294967296, false)
	importer = null
	exporter = null
	await process_frame
	var released := import_ref.get_ref() == null and export_ref.get_ref() == null
	if not stock_import or stock_export[0] != OK or stock_export[2] <= 0 or not released:
		failures += 1
	print("GLTF_STAGE_ERRORS failures=", failures, " stock_import=", stock_import,
		" stock_export=", stock_export[2] > 0, " released=", released)
	quit(0 if failures == 0 else 1)
