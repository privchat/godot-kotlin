extends SceneTree

const EXTENSION := "res://scripts/kotlin_gltf_scene_node.kt"

func _initialize() -> void:
	_probe.call_deferred()

func _make_scene(authored_root: bool) -> Node3D:
	var nodes := [
		{"name": "AuthoredMarker", "translation": [2.0, 3.0, 4.0], "children": [1]},
		{"name": "StockFallback", "translation": [5.0, 6.0, 7.0]},
	] if authored_root else [
		{"name": "StockRoot", "children": [1, 2]},
		{"name": "AuthoredMarker", "translation": [2.0, 3.0, 4.0]},
		{"name": "StockFallback", "translation": [5.0, 6.0, 7.0]},
	]
	var data := {
		"asset": {"version": "2.0"},
		"extensionsUsed": ["GODOT_single_root"],
		"scene": 0, "scenes": [{"nodes": [0]}], "nodes": nodes,
	}
	var document := GLTFDocument.new()
	var state := GLTFState.new()
	if document.append_from_buffer(JSON.stringify(data).to_utf8_buffer(), "", state) != OK:
		return null
	return document.generate_scene(state) as Node3D

func _authored_check(scene: Node3D, is_root: bool) -> bool:
	if scene == null:
		return false
	var marker := scene if is_root else scene.get_node_or_null("AuthoredMarker") as Node3D
	var fallback := scene.get_node_or_null("StockFallback") as Node3D
	return (marker is Marker3D and marker.name == &"AuthoredMarker"
		and marker.get_meta(&"authored_context", "") == ("root" if is_root else "child")
		and marker.position == Vector3(2, 3, 4) and (marker.owner == null if is_root else marker.owner == scene)
		and fallback != null and fallback.get_class() == "Node3D" and not fallback.has_meta(&"authored_context")
		and fallback.position == Vector3(5, 6, 7) and fallback.owner == scene
		and scene.get_meta(&"imported_children", -1) == (1 if is_root else 2))

func _probe() -> void:
	var extension_script := load(EXTENSION) as Script
	if extension_script == null or not extension_script.can_instantiate():
		print("GLTF_SCENE_NODE_RESULT failures=1 mount=false")
		quit(1)
		return
	var extension := GLTFDocumentExtension.new()
	extension.set_script(extension_script)
	GLTFDocument.register_gltf_document_extension(extension, true)
	var root := _make_scene(true)
	var child := _make_scene(false)
	var pos := _authored_check(root, true) and _authored_check(child, false)

	var packed := PackedScene.new()
	var restored: Node3D
	if child != null and packed.pack(child) == OK:
		restored = packed.instantiate() as Node3D
	var persisted := _authored_check(restored, false)

	GLTFDocument.unregister_gltf_document_extension(extension)
	var stock := _make_scene(true)
	var disabled := (stock != null and stock.get_class() == "Node3D" and stock.name == &"AuthoredMarker"
		and not stock.has_meta(&"authored_context") and not stock.has_meta(&"imported_children"))
	GLTFDocument.register_gltf_document_extension(extension, true)
	var repeated := _make_scene(true)
	var enabled := _authored_check(repeated, true)
	GLTFDocument.unregister_gltf_document_extension(extension)

	var refs: Array[WeakRef] = [weakref(extension)]
	# The generated root owns its children. The extension does not keep a reference to any generated node.
	for scene: Node3D in [root, child, restored, stock, repeated]:
		if scene != null:
			refs.append(weakref(scene))
			for node in scene.get_children():
				refs.append(weakref(node))
			scene.free()
	if EXTENSION.ends_with(".cs"):
		extension.call("dispose_reference")
	extension = null
	var released := true
	for reference in refs:
		released = released and reference.get_ref() == null
	var passed := pos and persisted and disabled and enabled and released
	print("GLTF_SCENE_NODE_WORKFLOW authored=", pos, " persisted=", persisted, " disabled=", disabled,
		" repeated=", enabled, " released=", released)
	print("GLTF_SCENE_NODE_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
