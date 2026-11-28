extends SceneTree

const EXTENSION := "res://scripts/kotlin_gltf_import_policy.kt"

func _initialize() -> void:
	_probe.call_deferred()

func _fixture(name: String) -> String:
	return JSON.stringify({
		"asset": {"version": "2.0"},
		"scene": 0,
		"scenes": [{"nodes": [0]}],
		"nodes": [{"name": "Root", "children": [1, 2]},
			{"name": name, "translation": [2.0, 3.0, 4.0]}, {"name": "Stock"}],
	})

func _run(name: String, from_file: bool, approved: bool, errors: Array[int], refs: Array[WeakRef]) -> bool:
	var document := GLTFDocument.new()
	var state := GLTFState.new()
	var source := _fixture(name)
	var result: int
	if from_file:
		var path := "user://gltf-import-policy-%s.gltf" % OS.get_process_id()
		var file := FileAccess.open(path, FileAccess.WRITE)
		if file == null:
			return false
		file.store_string(source)
		file.close()
		result = document.append_from_file(path, state)
		if DirAccess.remove_absolute(path) != OK:
			return false
	else:
		result = document.append_from_buffer(source.to_utf8_buffer(), "", state)
	errors.append(result)
	for node in state.get_nodes():
		refs.append(weakref(node))
	if result != OK:
		return false
	var scene := document.generate_scene(state)
	if scene == null:
		return false
	var target := scene.find_child("ApprovedAsset" if approved else name) as Node3D
	var stock := scene.find_child("Stock") as Node3D
	var changed := target != null and target.position == Vector3(2, 3, 4) and stock != null \
		and (not approved or scene.find_child(name) == null)
	refs.append(weakref(scene))
	scene.free()
	return changed

func _probe() -> void:
	var script := load(EXTENSION) as Script
	if script == null or not script.can_instantiate():
		print("GLTF_IMPORT_POLICY_RESULT failures=1 mount=false")
		quit(1)
		return
	var extension := GLTFDocumentExtension.new()
	extension.set_script(script)
	var refs: Array[WeakRef] = [weakref(extension)]
	var errors: Array[int] = []
	GLTFDocument.register_gltf_document_extension(extension, true)
	var buffer := _run("SourceAsset", false, true, errors, refs)
	var file := _run("SourceAsset", true, true, errors, refs)
	var blocked_buffer := not _run("ForbiddenAsset", false, false, errors, refs)
	var blocked_file := not _run("ForbiddenAsset", true, false, errors, refs)
	var veto := blocked_buffer and blocked_file and errors == [OK, OK, ERR_INVALID_DATA, ERR_INVALID_DATA]
	GLTFDocument.unregister_gltf_document_extension(extension)
	var stock := _run("ForbiddenAsset", false, false, errors, refs)
	GLTFDocument.register_gltf_document_extension(extension, true)
	var repeated := _run("SourceAsset", true, true, errors, refs)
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
	var released := refs.size() >= 12
	for reference in refs:
		released = released and reference.get_ref() == null
	print("GLTF_IMPORT_POLICY_SHARED buffer=", buffer, " file=", file, " veto=", veto,
		" stock=", stock, " repeated=", repeated, " released=", released)
	var passed := buffer and file and veto and stock and repeated and released
	print("GLTF_IMPORT_POLICY_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
