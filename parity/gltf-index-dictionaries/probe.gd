extends SceneTree

const SOURCE := "res://scripts/kotlin_gltf_index_dictionaries.kt"


func _initialize() -> void:
	_run.call_deferred()


func _fixture() -> Node3D:
	var scene := Node3D.new()
	scene.name = "SkinnedRoot"
	var rig := Skeleton3D.new()
	rig.name = "Rig"
	scene.add_child(rig)
	rig.add_bone("RootBone")
	rig.add_bone("TipBone")
	rig.set_bone_parent(1, 0)
	rig.set_bone_rest(1, Transform3D(Basis.IDENTITY, Vector3(0, 1, 0)))

	var geometry: Array = []
	geometry.resize(Mesh.ARRAY_MAX)
	geometry[Mesh.ARRAY_VERTEX] = PackedVector3Array([Vector3.ZERO, Vector3.RIGHT, Vector3.UP])
	geometry[Mesh.ARRAY_BONES] = PackedInt32Array([0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0])
	geometry[Mesh.ARRAY_WEIGHTS] = PackedFloat32Array([1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0])
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, geometry)
	var skinned := MeshInstance3D.new()
	skinned.name = "Triangle"
	skinned.mesh = mesh
	skinned.skeleton = ^"../Rig"
	var skin := Skin.new()
	skin.add_bind(0, Transform3D.IDENTITY)
	skin.add_bind(1, Transform3D(Basis.IDENTITY, Vector3(0, -1, 0)))
	skinned.skin = skin
	scene.add_child(skinned)

	var playback := AnimationPlayer.new()
	playback.name = "Player"
	scene.add_child(playback)
	var animation := Animation.new()
	animation.length = 1.0
	var track := animation.add_track(Animation.TYPE_POSITION_3D)
	animation.track_set_path(track, ^"Rig:RootBone")
	animation.position_track_insert_key(track, 0.0, Vector3.ZERO)
	animation.position_track_insert_key(track, 1.0, Vector3(0, 2, 0))
	var library := AnimationLibrary.new()
	library.add_animation(&"bend", animation)
	playback.add_animation_library(&"", library)
	return scene


func _roundtrip(mapper: Node, skeleton: GLTFSkeleton, skin: GLTFSkin, extension: String) -> bool:
	var paths := [
		"user://gltf-index-rig-%d.%s" % [OS.get_process_id(), extension],
		"user://gltf-index-skin-%d.%s" % [OS.get_process_id(), extension],
	]
	var objects := [skeleton, skin]
	var loaded := []
	for index in paths.size():
		if ResourceSaver.save(objects[index], paths[index]) != OK:
			return false
		loaded.append(ResourceLoader.load(paths[index], "", ResourceLoader.CACHE_MODE_IGNORE))
		if DirAccess.remove_absolute(paths[index]) != OK or loaded.back() == null:
			return false
	return mapper.call("saved", loaded[0], loaded[1]) == true


func _run() -> void:
	var mapper := load(SOURCE).new() as Node
	var scene := _fixture()
	root.add_child(scene)
	var state := GLTFState.new()
	var document := GLTFDocument.new()
	var imported: Node
	var appended := document.append_from_scene(scene, state) == OK and state.get_skeletons().size() == 1
	var remapped := false
	var animated := false
	var skinned := false
	var reimported := false
	if appended:
		var skeleton: GLTFSkeleton = state.get_skeletons()[0]
		var old := skeleton.get_godot_bone_node()
		remapped = mapper.call("remap", skeleton) == true and old.has(0) and old.has(1)
		var bytes := document.generate_buffer(state)
		var gltf := state.json
		if not bytes.is_empty() and gltf.get("animations", []).size() == 1:
			var channels: Array = gltf["animations"][0]["channels"]
			animated = channels.size() == 1 and channels[0]["target"]["path"] == "translation" \
				and int(channels[0]["target"]["node"]) == int(old[1]) \
				and gltf["nodes"][int(old[1])]["name"] == "TipBone"
		var skins := state.get_skins()
		skinned = skins.size() == 1 and mapper.call("inspect_skin", skins[0]) == true
		var reader := GLTFDocument.new()
		var imported_state := GLTFState.new()
		if not bytes.is_empty() and reader.append_from_buffer(bytes, "", imported_state) == OK:
			imported = reader.generate_scene(imported_state)
			if imported != null:
				var rigs := imported.find_children("*", "Skeleton3D", true, false)
				reimported = rigs.size() == 1 and rigs[0].get_bone_count() == 2 \
					and rigs[0].find_bone("RootBone") == 0 and rigs[0].find_bone("TipBone") == 1

	var skeleton_copy := GLTFSkeleton.new()
	var skin_copy := GLTFSkin.new()
	var replaced: bool = mapper.call("replace", skeleton_copy, skin_copy) == true
	var text := _roundtrip(mapper, skeleton_copy, skin_copy, "tres")
	var binary := _roundtrip(mapper, skeleton_copy, skin_copy, "res")
	var refused := true
	var captured_once := true
	if not ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
		refused = mapper.call("refuse", skeleton_copy, skin_copy) == true
		captured_once = mapper.call("capture_once", skeleton_copy, skin_copy) == true
		print("GLTF_INDEX_DICT_NATIVE refused=", refused, " captured_once=", captured_once)
	var cleared: bool = mapper.call("clear", skeleton_copy, skin_copy) == true
	var owned := [scene.get_instance_id(), mapper.get_instance_id()]
	if imported != null:
		owned.append(imported.get_instance_id())
		imported.free()
	scene.free()
	mapper.free()
	var cleaned := owned.all(func(id: int): return not is_instance_id_valid(id))
	print("GLTF_INDEX_DICT_SHARED appended=", appended, " remapped=", remapped, " animated=", animated,
		" skinned=", skinned, " reimported=", reimported, " replaced=", replaced, " text=", text, " binary=", binary,
		" cleared=", cleared, " cleaned=", cleaned)
	var passed := appended and remapped and animated and skinned and reimported and replaced \
		and text and binary and cleared and cleaned and refused and captured_once
	print("GLTF_INDEX_DICT_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
