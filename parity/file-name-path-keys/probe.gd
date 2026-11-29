extends SceneTree

const SOURCE := "res://scripts/kotlin_file_name_path_keys.kt"

func _initialize() -> void:
	_probe.call_deferred()

func _engine_collisions() -> bool:
	var text := {}
	text["雪"] = 1
	text[&"雪"] = 2
	var paths := {}
	paths[NodePath("Root//Child:field")] = 1
	paths[NodePath("Root/Child:field")] = 2
	var disjoint := {"same": "text", NodePath("same"): "path"}
	return text.size() == 1 and text.get("雪") == 2 and paths.size() == 1 \
		and paths.get(NodePath("Root/Child:field")) == 2 and disjoint.size() == 2

func _verify_refusals(copy: Node, path: String) -> bool:
	var refused: bool = copy.call("rejects_collisions", path)
	var reader := FileAccess.open(path, FileAccess.READ)
	if reader == null:
		return false
	var value := reader.get_var() as Dictionary
	var kept: bool = value.size() == 2 and value.get("same") == "text" and value.get(NodePath("same")) == "path" \
		and reader.get_position() == reader.get_length()
	reader.close()
	var removed := DirAccess.remove_absolute(path) == OK
	print("FILE_NAME_PATH_KEYS_KOTLIN refused=", refused, " kept=", kept, " cleaned=", removed)
	return refused and kept and removed

func _probe() -> void:
	var script := load(SOURCE) as Script
	var copy := script.new() as Node if script and script.can_instantiate() else null
	if copy == null:
		print("FILE_NAME_PATH_KEYS_RESULT failures=1 mount=false")
		quit(1)
		return
	var names: Dictionary[StringName, NodePath] = {&"雪": ^"Branch:property"}
	var paths: Dictionary[NodePath, StringName] = {^"Branch:property": &"雪"}
	var scope := "user://file-name-path-keys-%s" % OS.get_process_id()
	var source := scope + "-source.bin"
	var target := scope + "-target.bin"
	var writer := FileAccess.open(source, FileAccess.WRITE)
	if writer == null:
		copy.free()
		print("FILE_NAME_PATH_KEYS_RESULT failures=1 fixture=false")
		quit(1)
		return
	writer.store_var({&"雪/name": "name", ^"same": "path", "same": "text", "names": names, "list": [paths]})
	writer.close()
	var copied: bool = copy.call("copy_dictionary", source, target)
	var original := FileAccess.get_file_as_bytes(source)
	var identical := not original.is_empty() and original == FileAccess.get_file_as_bytes(target)
	var reader := FileAccess.open(target, FileAccess.READ)
	var kinds := false
	var typed := false
	if reader != null:
		var value := reader.get_var() as Dictionary
		var has_name := false
		for key: Variant in value.keys():
			if typeof(key) == TYPE_STRING_NAME and key == &"雪/name":
				has_name = true
		kinds = has_name and value.get(^"same") == "path" and value.get("same") == "text"
		var typed_names := value.get("names", {}) as Dictionary
		var items := value.get("list", []) as Array
		if items.size() == 1:
			var typed_paths := items[0] as Dictionary
			typed = typed_names.get_typed_key_builtin() == TYPE_STRING_NAME \
				and typed_names.get_typed_value_builtin() == TYPE_NODE_PATH and typed_names.get(&"雪") == ^"Branch:property" \
				and typed_paths.get_typed_key_builtin() == TYPE_NODE_PATH \
				and typed_paths.get_typed_value_builtin() == TYPE_STRING_NAME and typed_paths.get(^"Branch:property") == &"雪"
		reader.close()
	var engine_rules := _engine_collisions()
	var refused := true
	if not "--shared" in OS.get_cmdline_user_args():
		refused = _verify_refusals(copy, scope + "-refusal.bin")
	var source_removed := DirAccess.remove_absolute(source) == OK
	var target_removed := DirAccess.remove_absolute(target) == OK
	var reference: WeakRef = weakref(copy)
	copy.free()
	var cleanup := reference.get_ref() == null and source_removed and target_removed
	print("FILE_NAME_PATH_KEYS_SHARED copied=", copied, " kinds=", kinds, " typed=", typed,
		" engine_rules=", engine_rules, " identical=", identical, " cleanup=", cleanup)
	var passed := copied and kinds and typed and engine_rules and identical and cleanup and refused
	print("FILE_NAME_PATH_KEYS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
