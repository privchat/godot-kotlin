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
	var writer := FileAccess.open(path, FileAccess.WRITE)
	if writer == null:
		return false
	writer.store_var({[NodePath("x".repeat(1025))]: "oversized path"})
	writer.store_var("path-tail")
	writer.store_var({{"value": StringName("x".repeat(1025))}: "oversized name"})
	writer.store_var("name-tail")
	writer.close()
	var rejected_reads: bool = copy.call("rejects_oversized_compound_paths", path)
	var removed := DirAccess.remove_absolute(path) == OK
	print("FILE_NAME_PATH_KEYS_KOTLIN refused=", refused, " kept=", kept, " bounded_reads=", rejected_reads, " cleaned=", removed)
	return refused and kept and rejected_reads and removed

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
	var content := "Root/雪:field"
	var name := StringName(content)
	var path := NodePath("Root//雪:field")
	var path_array: Array[NodePath] = [path]
	var path_dict: Dictionary[String, NodePath] = {"value": path}
	var name_dict: Dictionary[String, StringName] = {"value": name}
	var array_keys: Dictionary[Array, String] = {path_array: "path", [content]: "text", [name]: "name", [name_dict]: "nested name"}
	var dictionary_keys: Dictionary[Dictionary, String] = {path_dict: "path", {"value": content}: "text", name_dict: "name"}
	writer.store_var({&"雪/name": "name", ^"same": "path", "same": "text", "names": names, "list": [paths],
		"array_keys": array_keys, "dictionary_keys": dictionary_keys})
	writer.close()
	var copied: bool = copy.call("copy_dictionary", source, target)
	var original := FileAccess.get_file_as_bytes(source)
	var identical := not original.is_empty() and original == FileAccess.get_file_as_bytes(target)
	var reader := FileAccess.open(target, FileAccess.READ)
	var kinds := false
	var typed := false
	var compound := false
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
		var arrays := value.get("array_keys", {}) as Dictionary
		var dictionaries := value.get("dictionary_keys", {}) as Dictionary
		var stored_array := arrays.find_key("path") as Array
		var stored_name_dict := dictionaries.find_key("name") as Dictionary
		var normalized := NodePath("Root/雪:field")
		compound = arrays.size() == 4 and dictionaries.size() == 3 \
			and arrays.get([normalized]) == "path" and stored_array.get_typed_builtin() == TYPE_NODE_PATH \
			and arrays.get([content]) == "text" and arrays.get([name]) == "name" \
			and arrays.get([{"value": name}]) == "nested name" \
			and dictionaries.get({"value": normalized}) == "path" \
			and dictionaries.get({"value": content}) == "text" and dictionaries.get({"value": name}) == "name" \
			and stored_name_dict.get_typed_value_builtin() == TYPE_STRING_NAME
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
		" engine_rules=", engine_rules, " compound=", compound, " identical=", identical, " cleanup=", cleanup)
	var passed := copied and kinds and typed and engine_rules and compound and identical and cleanup and refused
	print("FILE_NAME_PATH_KEYS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
