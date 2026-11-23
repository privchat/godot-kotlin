extends SceneTree

const EXTENSION := "res://scripts/kotlin_gltf_node_injection.kt"

func _initialize() -> void:
	_probe.call_deferred()

func _import_into(state: GLTFState, root_name: String) -> Node3D:
	var source := {
		"asset": {"version": "2.0"},
		"extensionsUsed": ["GODOT_single_root"],
		"scene": 0,
		"scenes": [{"nodes": [0]}],
		"nodes": [{"name": root_name, "translation": [2, 3, 4]}],
	}
	var document := GLTFDocument.new()
	if document.append_from_buffer(JSON.stringify(source).to_utf8_buffer(), "", state) != OK:
		return null
	return document.generate_scene(state) as Node3D

func _injected_scene(scene: Node3D) -> bool:
	if scene == null or scene.name != &"InjectAnchor" or scene.position != Vector3(2, 3, 4) or scene.get_child_count() != 1:
		return false
	var child := scene.get_node_or_null("InjectedChild") as Node3D
	return (child != null and child.get_class() == "Node3D" and child.position == Vector3(5, 6, 7)
		and child.owner == scene and child.get_meta(&"author_injected", false) == true)

func _probe() -> void:
	var mounted := load(EXTENSION) as Script
	if mounted == null or not mounted.can_instantiate():
		print("GLTF_NODE_INJECTION_RESULT failures=1 mount=false")
		quit(1)
		return
	var extension := GLTFDocumentExtension.new()
	extension.set_script(mounted)
	GLTFDocument.register_gltf_document_extension(extension, true)

	var state := GLTFState.new()
	var root := _import_into(state, "InjectAnchor")
	var injected := _injected_scene(root)
	var nodes := state.get_nodes()
	var injections: Array[WeakRef] = []
	var mapped := false
	if nodes.size() == 2 and injected:
		mapped = (nodes[1].parent == 0 and nodes[0].children == PackedInt32Array([1])
			and state.get_scene_node(1) == root.get_child(0))
		injections.append(weakref(nodes[1]))
	nodes = []
	# Drop state-owned glTF nodes explicitly so the test is independent of managed wrapper GC timing.
	state.set_nodes([])
	state = null
	var retained_scene := _injected_scene(root)

	var packed := PackedScene.new()
	var restored: Node3D
	if root != null and packed.pack(root) == OK:
		restored = packed.instantiate() as Node3D
	var persisted := _injected_scene(restored)

	var declined := _import_into(GLTFState.new(), "StockFallback")
	var refused := declined != null and declined.name == &"StockFallback" and declined.get_child_count() == 0

	GLTFDocument.unregister_gltf_document_extension(extension)
	var stock := _import_into(GLTFState.new(), "InjectAnchor")
	var disabled := stock != null and stock.get_child_count() == 0
	GLTFDocument.register_gltf_document_extension(extension, true)
	var repeated := _import_into(GLTFState.new(), "InjectAnchor")
	var enabled := _injected_scene(repeated) and repeated != root
	GLTFDocument.unregister_gltf_document_extension(extension)

	var references: Array[WeakRef] = [weakref(extension)]
	for scene: Node3D in [root, restored, declined, stock, repeated]:
		if scene != null:
			references.append(weakref(scene))
			for child in scene.get_children():
				references.append(weakref(child))
			scene.free()
	if EXTENSION.ends_with(".cs"):
		extension.call("dispose_reference")
	extension = null
	var released := true
	for reference in references + injections:
		released = released and reference.get_ref() == null
	var passed := injected and mapped and retained_scene and persisted and refused and disabled and enabled and released
	print("GLTF_NODE_INJECTION_WORKFLOW injected=", injected, " mapped=", mapped, " detached=", retained_scene,
		" persisted=", persisted, " refused=", refused, " disabled=", disabled, " repeated=", enabled, " released=", released)
	print("GLTF_NODE_INJECTION_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
