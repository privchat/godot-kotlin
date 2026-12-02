extends SceneTree

const SCRIPT := "res://scripts/kotlin_gltf_animation_pointer.kt"
const CUSTOM_PATH := ^"CameraMount:h_offset"
const UNKNOWN_PATH := ^"CameraMount:v_offset"
const IMPORTED_CAMERA := ^"PointerRig/CameraMount"
const IMPORTED_CUSTOM := ^"PointerRig/CameraMount:h_offset"
const ROOT_NAME := "PointerRig"

func _initialize() -> void:
	_probe.call_deferred()

func _make_scene() -> Node3D:
	var root := Node3D.new()
	root.name = ROOT_NAME
	var camera := Camera3D.new()
	camera.name = "CameraMount"
	camera.set_meta("extras", {"horizontal_offset": 0.25, "vertical_offset": 0.0})
	root.add_child(camera)
	camera.owner = root
	var player := AnimationPlayer.new()
	root.add_child(player)
	player.owner = root
	var library := AnimationLibrary.new()
	var animation := Animation.new()
	animation.length = 1.0
	for path: NodePath in [CUSTOM_PATH, UNKNOWN_PATH]:
		var track := animation.add_track(Animation.TYPE_VALUE)
		animation.track_set_path(track, path)
		animation.track_insert_key(track, 0.0, 0.25)
		animation.track_insert_key(track, 1.0, 1.5)
	var position_track := animation.add_track(Animation.TYPE_POSITION_3D)
	animation.track_set_path(position_track, ^"CameraMount")
	animation.position_track_insert_key(position_track, 0.0, Vector3.ZERO)
	animation.position_track_insert_key(position_track, 1.0, Vector3.UP)
	library.add_animation(&"framing", animation)
	player.add_animation_library(&"", library)
	return root

func _camera_index(data: Dictionary) -> int:
	var nodes: Array = data.get("nodes", [])
	for i in range(nodes.size()):
		if nodes[i].get("name") == "CameraMount":
			return i
	return -1

func _pointers(data: Dictionary) -> Array[String]:
	var pointers: Array[String] = []
	for animation: Dictionary in data.get("animations", []):
		for channel: Dictionary in animation.get("channels", []):
			var target: Dictionary = channel.get("target", {})
			var extensions: Dictionary = target.get("extensions", {})
			var animation_pointer: Dictionary = extensions.get("KHR_animation_pointer", {})
			if animation_pointer.has("pointer"):
				pointers.append(animation_pointer.pointer)
	return pointers

func _round_trip(active: bool, artifact_path: String = "") -> Dictionary:
	var root := _make_scene()
	var state := GLTFState.new()
	var document := GLTFDocument.new()
	document.root_node_mode = GLTFDocument.ROOT_NODE_MODE_KEEP_ROOT
	if document.append_from_scene(root, state) != OK:
		root.free()
		return {}
	var binary := document.generate_buffer(state)
	root.free()
	if binary.size() < 20 or binary.slice(0, 4).get_string_from_ascii() != "glTF":
		return {}
	if not artifact_path.is_empty():
		var output := FileAccess.open(artifact_path, FileAccess.WRITE)
		if output == null:
			return {}
		output.store_buffer(binary)
		output.close()
	var imported := GLTFState.new()
	var reader := GLTFDocument.new()
	if reader.append_from_buffer(binary, "res://camera-framing.glb", imported) != OK:
		return {}
	var camera_index := _camera_index(imported.json)
	if camera_index < 0:
		return {}
	var pointer := "/nodes/%d/extras/horizontal_offset" % camera_index
	var camera_json: Dictionary = imported.json.nodes[camera_index]
	var extras: Dictionary = camera_json.get("extras", {})
	var exported: bool = (_pointers(imported.json) == [pointer] and extras.get("horizontal_offset") == 0.25)
	var unknown := "/nodes/%d/extras/vertical_offset" % camera_index
	var unknown_refused := not unknown in _pointers(imported.json)
	if active:
		var declined := GLTFDocument.import_object_model_property(imported, unknown)
		unknown_refused = unknown_refused and (declined == null or not declined.has_node_paths())
	var scene := reader.generate_scene(imported)
	if scene == null:
		return {}
	var players := scene.find_children("*", "AnimationPlayer", true, false)
	var cameras := scene.find_children("CameraMount", "Camera3D", true, false)
	var exact := false
	var sampled := false
	var core := false
	if players.size() == 1 and cameras.size() == 1:
		var player := players[0] as AnimationPlayer
		var camera := cameras[0] as Camera3D
		if player.has_animation(&"framing"):
			var animation := player.get_animation(&"framing")
			var track := animation.find_track(IMPORTED_CUSTOM, Animation.TYPE_VALUE)
			var position_track := animation.find_track(IMPORTED_CAMERA, Animation.TYPE_POSITION_3D)
			get_root().add_child(scene)
			player.play(&"framing")
			player.seek(0.5, true)
			core = position_track >= 0 and is_equal_approx(camera.position.y, 0.5)
			if active and track >= 0:
				exact = (animation.get_track_count() == 2 and animation.track_get_key_count(track) == 2
					and is_equal_approx(animation.track_get_key_time(track, 0), 0.0)
					and is_equal_approx(animation.track_get_key_time(track, 1), 1.0)
					and is_equal_approx(animation.track_get_key_value(track, 0), 0.25)
					and is_equal_approx(animation.track_get_key_value(track, 1), 1.5))
				sampled = is_equal_approx(camera.h_offset, 0.875) and is_zero_approx(camera.v_offset)
			elif not active:
				exact = animation.get_track_count() == 1 and track < 0 and is_zero_approx(camera.h_offset)
	scene.free()
	if not active:
		return {"stock": _pointers(imported.json).is_empty() and core and exact}
	return {"exported": exported, "imported": exact, "sampled": sampled, "core": core, "unknown_refused": unknown_refused}

func _probe() -> void:
	var script := load(SCRIPT) as Script
	if script == null or not script.can_instantiate():
		print("GLTF_ANIMATION_POINTER_RESULT failures=1 mount=false")
		quit(1)
		return
	var extension := GLTFDocumentExtension.new()
	extension.set_script(script)
	var extension_id := extension.get_instance_id()
	var typed_refusal := true
	if SCRIPT.ends_with(".kt"):
		# The native callback accepts the engine's typed Array[NodePath], even when a direct call has the same elements.
		var untyped := [IMPORTED_CAMERA]
		var invalid: Variant = extension.callv("_import_object_model_property", [
			GLTFState.new(), PackedStringArray(["nodes", "1", "extras", "horizontal_offset"]), untyped,
		])
		typed_refusal = invalid == null
		print("GLTF_ANIMATION_POINTER_TYPED untyped_refused=", typed_refusal)
	var exported := true
	var imported := true
	var sampled := true
	var refused := true
	var core := true
	var unregistered := true
	var mapping_cleanup := true
	for cycle in range(2):
		GLTFDocument.register_gltf_document_extension(extension, true)
		var result := _round_trip(true)
		exported = exported and result.get("exported", false)
		imported = imported and result.get("imported", false)
		sampled = sampled and result.get("sampled", false)
		refused = refused and result.get("unknown_refused", false)
		core = core and result.get("core", false)
		GLTFDocument.unregister_gltf_document_extension(extension)
		var declared: Variant = extension.call("release_pointer_mappings")
		mapping_cleanup = mapping_cleanup and declared is Array and declared.size() == 2
		if declared is Array:
			for id: int in declared:
				mapping_cleanup = mapping_cleanup and not is_instance_id_valid(id)
		unregistered = unregistered and _round_trip(false).get("stock", false)
	if extension.has_method("ReleaseManagedReference"):
		extension.call("ReleaseManagedReference")
	extension = null
	var released := mapping_cleanup and not is_instance_id_valid(extension_id)
	var passed := typed_refusal and exported and imported and sampled and refused and core and unregistered and released
	print("GLTF_ANIMATION_POINTER_WORKFLOW exported=", exported, " imported=", imported, " sampled=", sampled,
		" refused=", refused, " core=", core, " unregistered=", unregistered, " released=", released)
	print("GLTF_ANIMATION_POINTER_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
