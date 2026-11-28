extends SceneTree

const SEED := {"keep": "native", "replace": 1.0, "nested": {"payload": [true, null, "雪"]}}
const OTHER := {"unrelated": [1.0, 2.0, 3.0]}
const METADATA := {"channels": ["base", null, true]}

func _initialize() -> void:
	_probe.call_deferred()

func _probe() -> void:
	var script := load("res://scripts/kotlin_gltf_document_extras.kt") as Script
	var extension := script.new() as GLTFDocumentExtension if script and script.can_instantiate() else null
	var id := extension.get_instance_id() if extension != null else 0
	var live := extension != null
	var committed := live
	var cancelled := live
	var invalid := live
	var oversized := live
	var shaped := live
	var absent := live
	var stable := live
	var late := live
	var unregistered := live
	if live:
		for cycle in range(2):
			GLTFDocument.register_gltf_document_extension(extension, true)
			var exported := _export(SEED, 0)
			var changed := {"keep": "native", "replace": 2.5, "nested": SEED.nested, "label": "地形🎮", "enabled": true, "metadata": METADATA}
			committed = committed and exported.status == OK and exported.extras == changed and exported.previous == "native"
			stable = stable and exported.preserved
			late = late and exported.late_refused
			var skipped := _export(SEED, 1)
			cancelled = cancelled and skipped.status == ERR_SKIP and skipped.extras == SEED and skipped.preserved
			var rejected := _export(SEED, 2)
			invalid = invalid and rejected.status == ERR_INVALID_DATA and rejected.extras == SEED and rejected.preserved
			var limited := _export(SEED, 3)
			oversized = oversized and limited.status == ERR_INVALID_DATA and limited.extras == SEED and limited.preserved
			var scalar := _export("preexisting scalar", 0)
			shaped = shaped and scalar.status == ERR_INVALID_DATA and scalar.extras == "preexisting scalar" and scalar.preserved
			var fresh := _export(null, 0)
			absent = absent and fresh.status == OK and fresh.extras == {"label": "地形🎮", "replace": 2.5, "enabled": true, "metadata": METADATA}
			GLTFDocument.unregister_gltf_document_extension(extension)
			var original := _export(SEED, 0)
			unregistered = unregistered and original.status == null and original.extras == SEED and original.preserved
	if extension != null and extension.has_method("ReleaseManagedReference"):
		extension.call("ReleaseManagedReference")
	extension = null
	var released := not is_instance_id_valid(id)
	print("GLTF_DOCUMENT_EXTRAS_SHARED committed=", committed, " cancelled=", cancelled, " invalid=", invalid,
		" oversized=", oversized, " shape=", shaped, " absent=", absent, " stable=", stable,
		" late=", late, " unregistered=", unregistered, " released=", released)
	var passed := committed and cancelled and invalid and oversized and shaped and absent and stable and late and unregistered and released
	print("GLTF_DOCUMENT_EXTRAS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)

func _export(extras: Variant, mode: int) -> Dictionary:
	var root := MeshInstance3D.new()
	root.mesh = BoxMesh.new()
	root.name = "GltfDocumentExtras"
	root.set_meta("extras", {"scope": "node"})
	var state := GLTFState.new()
	state.set_additional_data(&"fixture_mode", mode)
	var document := GLTFDocument.new()
	document.root_node_mode = GLTFDocument.ROOT_NODE_MODE_KEEP_ROOT
	var appended := document.append_from_scene(root, state)
	if extras != null:
		state.json["extras"] = extras
	state.json["application_marker"] = OTHER
	var buffer := document.generate_buffer(state) if appended == OK else PackedByteArray()
	root.free()
	var current: Variant = state.json.get("extras")
	var late_refused: bool = not current is Dictionary or not current.has("late")
	var data := _glb_json(buffer)
	if data.is_empty():
		return {"status": -1, "extras": null, "previous": "", "preserved": false, "late_refused": false}
	var nodes: Array = data.get("nodes", [])
	var preserved: bool = data.get("application_marker") == OTHER and nodes.size() == 1 \
		and nodes[0].get("extras") == {"scope": "node"}
	return {
		"status": state.get_additional_data(&"fixture_status"),
		"previous": state.get_additional_data(&"fixture_previous"),
		"extras": data.get("extras"),
		"preserved": preserved,
		"late_refused": late_refused,
	}


func _glb_json(buffer: PackedByteArray) -> Dictionary:
	if buffer.size() < 20 or buffer.decode_u32(0) != 0x46546c67 or buffer.decode_u32(4) != 2 \
		or buffer.decode_u32(8) != buffer.size() or buffer.decode_u32(16) != 0x4e4f534a:
		return {}
	var end := 20 + buffer.decode_u32(12)
	if end + 8 > buffer.size() or buffer.decode_u32(end + 4) != 0x004e4942 \
		or end + 8 + buffer.decode_u32(end) != buffer.size():
		return {}
	var parsed: Variant = JSON.parse_string(buffer.slice(20, end).get_string_from_utf8())
	return parsed if parsed is Dictionary else {}
