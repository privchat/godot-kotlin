@tool
extends EditorPlugin

const ADDON := "typed_workspace_145"
const EDITOR_NAME := "TypedWorkspace145"
const FIRST := "res://workspace-first.tscn"
const SECOND := "res://workspace-second.tscn"
const META := &"typed_workspace_145_plugin"
const ALPHA := "工作区甲"
const BETA := "工作区乙"
const MATH := {
	&"bounds": Rect2(0.25, -0.5, 4, 2),
	&"weights": Vector4(-0.5, 0.25, 1, -2),
	&"grid": Vector4i(-2147483648, -3, 2, 2147483647),
	&"rotation": Quaternion(0, 0, 0, 1),
	&"clip_plane": Plane(1, 0, 0, -2.5),
	&"volume": AABB(Vector3(1, 2, 3), Vector3(4, 5, 6)),
	&"canvas": Transform2D(Vector2(1, 0), Vector2(0, 2), Vector2(3, -4)),
	&"axes": Basis(Vector3(1, 0.25, 0), Vector3(0, 2, 0.5), Vector3(0.5, 0, 3)),
	&"pose": Transform3D(Vector3(1, 0.25, 0), Vector3(0, 2, 0.5), Vector3(0.5, 0, 3), Vector3(2, -4, 6.25)),
	&"frustum": Projection(Vector4(1, 0, 0.25, 0), Vector4(0, 2, 0, 0), Vector4(0, 0, 3, -1), Vector4(0, 0, -2, 1)),
	&"offset": Vector2(0.25, -0.5),
	&"extent": Vector2i(2, 3),
	&"direction": Vector3(-1, 0.5, 0.25),
	&"anchor": Vector3i(-2147483648, 0, 2147483647),
	&"region": Rect2i(1, 2, 3, 4),
	&"tint": Color.RED,
}

func _enter_tree() -> void:
	run.call_deferred()


func frames(count := 8) -> void:
	for frame in count:
		await get_tree().process_frame


func state_path(scene_path: String) -> String:
	return EditorInterface.get_editor_paths().get_project_settings_dir().path_join(
		"%s-editstate-%s.cfg" % [scene_path.get_file(), scene_path.md5_text()])


func state_config(scene: String) -> ConfigFile:
	var config := ConfigFile.new()
	return config if config.load(state_path(scene)) == OK else null


func state_data(scene: String) -> Dictionary:
	var config := state_config(scene)
	return config.get_value("editor_states", EDITOR_NAME, {}) if config != null else {}


func exact_math(nested: Dictionary) -> bool:
	var math: Dictionary = nested.get(&"math", {})
	if math.get_typed_key_builtin() != TYPE_STRING_NAME or math.size() != MATH.size():
		return false
	for key in MATH:
		var value: Variant = math.get(key)
		if typeof(value) != typeof(MATH[key]) or value != MATH[key]:
			return false
	return true


func typed_state(scene: String, marker: String) -> bool:
	var data := state_data(scene)
	if data.get_typed_key_builtin() != TYPE_STRING_NAME or data.get_typed_value_builtin() != TYPE_NIL:
		return false
	var nested: Dictionary = data.get(&"layout", {})
	var fields: Array = nested.get(&"fields", [])
	return typeof(data.get(&"revision")) == TYPE_STRING_NAME and data.get(&"revision") == StringName(marker) \
		and nested.get_typed_key_builtin() == TYPE_STRING_NAME and nested.get_typed_value_builtin() == TYPE_NIL \
		and typeof(nested.get(&"selected")) == TYPE_NODE_PATH and nested.get(&"selected") == ^"Anchor" \
		and typeof(nested.get(&"scroll")) == TYPE_VECTOR2 and nested.get(&"scroll") == Vector2(1.25, -2.5) \
		and not fields.is_typed() and fields == [null, true, 9007199254740993, 2.25, "备注🧭"] \
		and exact_math(nested)


func open(path: String) -> void:
	EditorInterface.open_scene_from_path(path)
	await frames()


func close() -> bool:
	var result := EditorInterface.close_scene() == OK
	await frames()
	return result


func poison(scene: String) -> bool:
	var cfg := state_config(scene)
	if cfg == null:
		return false
	var data: Dictionary = cfg.get_value("editor_states", EDITOR_NAME, {})
	var nested: Dictionary = data.get(&"layout", {})
	var fields: Array = nested.get(&"fields", [])
	if fields.is_empty():
		return false
	fields.append(Plane(1, 0, 0, INF))
	cfg.set_value("editor_states", EDITOR_NAME, data)
	if cfg.save(state_path(scene)) != OK:
		return false
	var serialized := state_data(scene)
	var recorded: Array = serialized[&"layout"][&"fields"]
	return recorded.size() == 6 and typeof(recorded.back()) == TYPE_PLANE and not recorded.back().is_finite()


func put_back(scene: String, data: PackedByteArray) -> bool:
	var file := FileAccess.open(state_path(scene), FileAccess.WRITE)
	if file == null:
		return false
	file.store_buffer(data)
	file.close()
	return FileAccess.get_file_as_bytes(state_path(scene)) == data


func run() -> void:
	await frames(14)
	EditorInterface.set_plugin_enabled(ADDON, true)
	await frames()
	var id := int(Engine.get_meta(META, 0))
	var plugin := instance_from_id(id) as EditorPlugin
	if plugin == null or not EditorInterface.is_plugin_enabled(ADDON):
		finish(false)
		return

	await open(FIRST)
	var staged: bool = plugin.call("stage", ALPHA) == true and plugin.call("reject_drafts") == true
	var saved: bool = EditorInterface.save_scene() == OK and typed_state(FIRST, ALPHA)
	var closed := await close()
	await open(SECOND)
	var distinct: bool = plugin.call("stage", BETA) == true and EditorInterface.save_scene() == OK \
		and typed_state(SECOND, BETA) and typed_state(FIRST, ALPHA)
	closed = await close() and closed

	var before: int = plugin.call("restored_count")
	await open(FIRST)
	var restored: bool = plugin.call("restored_count") > before and plugin.call("last_restored") == ALPHA
	closed = await close() and closed
	var encoded := FileAccess.get_file_as_bytes(state_path(FIRST))
	var poisoned := poison(FIRST)
	var arrived: int = plugin.call("received_count")
	before = plugin.call("restored_count")
	await open(FIRST)
	var refused: bool = poisoned and plugin.call("received_count") == arrived and plugin.call("restored_count") == before and plugin.call("last_restored") == ALPHA
	closed = await close() and closed
	var reverted := put_back(FIRST, encoded)
	before = plugin.call("restored_count")
	await open(FIRST)
	var recovered: bool = reverted and plugin.call("restored_count") > before and plugin.call("last_restored") == ALPHA \
		and typed_state(SECOND, BETA)
	EditorInterface.set_plugin_enabled(ADDON, false)
	await frames()
	var cleanup := not EditorInterface.is_plugin_enabled(ADDON) and not is_instance_id_valid(id)
	Engine.remove_meta(META)
	var passed := staged and saved and distinct and closed and restored and refused and recovered and cleanup
	print("CSHARP_EDITOR_WORKSPACE_STATE_SHARED staged=", staged, " saved=", saved, " distinct=", distinct,
		" closed=", closed, " restored=", restored, " refused=", refused, " recovered=", recovered, " cleanup=", cleanup)
	print("EDITOR_WORKSPACE_MATH shapes=", MATH.size(), " saved=", saved and distinct,
		" restored=", restored and recovered, " refused=", refused)
	finish(passed)


func finish(passed: bool) -> void:
	print("CSHARP_EDITOR_WORKSPACE_STATE_RESULT failures=", 0 if passed else 1)
	get_tree().quit(0 if passed else 1)
