extends SceneTree

const SOURCE := "res://scripts/kotlin_file_dictionary_keys.kt"
const MIN_KEY := -9223372036854775807 - 1
const MAX_KEY := 9223372036854775807

func _initialize() -> void:
	_probe.call_deferred()

func _kotlin_refusals(copy: Node, path: String) -> bool:
	var stored: bool = copy.call("rejects_key_writes", path)
	var reader := FileAccess.open(path, FileAccess.READ)
	if reader == null:
		return false
	var written := reader.get_var() as Dictionary
	var stable := written == {-1: "negative", "1": "text"} and reader.get_position() == reader.get_length()
	reader.close()
	var writer := FileAccess.open(path, FileAccess.WRITE)
	if writer == null:
		return false
	writer.store_var({"outer": [{Vector2(1.5, 2.5): "unsupported"}]})
	writer.store_var("tail")
	writer.close()
	var read_refused: bool = copy.call("rejects_key_reads", path)
	var cleaned := DirAccess.remove_absolute(path) == OK
	print("FILE_DICTIONARY_KEYS_KOTLIN write_refused=", stored, " stable=", stable, " read_refused=", read_refused,
		" cleaned=", cleaned)
	return stored and stable and read_refused and cleaned

func _probe() -> void:
	var script := load(SOURCE) as Script
	var copy := script.new() as Node if script and script.can_instantiate() else null
	if copy == null:
		print("FILE_DICTIONARY_KEYS_RESULT failures=1 mount=false")
		quit(1)
		return
	var path := "user://file-dictionary-keys-%s" % OS.get_process_id()
	var source := path + "-source.bin"
	var target := path + "-target.bin"
	var writer := FileAccess.open(source, FileAccess.WRITE)
	if writer == null:
		copy.free()
		print("FILE_DICTIONARY_KEYS_RESULT failures=1 fixture=false")
		quit(1)
		return
	var negative_zero := PackedByteArray([0, 0, 0, 128]).decode_float(0)
	var payload_nan := PackedByteArray([1, 0, 0, 0, 0, 0, 248, 127]).decode_double(0)
	var floats: Dictionary[float, String] = {
		1.0000000000000002: "precision", negative_zero: "zero", payload_nan: "nan",
		INF: "positive", -INF: "negative",
	}
	writer.store_var({MIN_KEY: "min", MAX_KEY: "max", 7: "integer", 7.0: "decimal", "7": "text", 0: null,
		negative_zero: null, "floats": floats, "nested": [{-9: "inside", "packed": PackedByteArray([0, 255])}]})
	writer.close()
	var copied: bool = copy.call("copy_dictionary", source, target)
	var original := FileAccess.get_file_as_bytes(source)
	var identical := not original.is_empty() and original == FileAccess.get_file_as_bytes(target)
	var reader := FileAccess.open(target, FileAccess.READ)
	var width := false
	var disjoint := false
	var nested := false
	var nil := false
	var floating := false
	if reader != null:
		var value := reader.get_var() as Dictionary
		width = value.get(MIN_KEY) == "min" and value.get(MAX_KEY) == "max"
		disjoint = value.get(7) == "integer" and value.get(7.0) == "decimal" and value.get("7") == "text"
		nil = value.has(0) and value.get(0) == null and value.has(0.0) and value.get(0.0) == null
		var actual_floats := value.get("floats", {}) as Dictionary
		floating = actual_floats.get_typed_key_builtin() == TYPE_FLOAT and actual_floats.get_typed_value_builtin() == TYPE_STRING \
			and actual_floats.size() == 5 and actual_floats.get(1.0000000000000002) == "precision" \
			and actual_floats.get(0.0) == "zero" and actual_floats.get(negative_zero) == "zero" \
			and actual_floats.get(NAN) == "nan" and actual_floats.get(INF) == "positive" and actual_floats.get(-INF) == "negative"
		var children := value.get("nested", []) as Array
		if children.size() == 1:
			var child := children[0] as Dictionary
			nested = child.get(-9) == "inside" and typeof(child.get("packed")) == TYPE_PACKED_BYTE_ARRAY \
				and child.get("packed") == PackedByteArray([0, 255])
		reader.close()
	var refused := true
	if not "--shared" in OS.get_cmdline_user_args():
		refused = _kotlin_refusals(copy, path + "-refusal.bin")
	var source_removed := DirAccess.remove_absolute(source) == OK
	var target_removed := DirAccess.remove_absolute(target) == OK
	var reference: WeakRef = weakref(copy)
	copy.free()
	var cleanup := reference.get_ref() == null and source_removed and target_removed
	print("FILE_DICTIONARY_KEYS_SHARED copied=", copied, " width=", width, " disjoint=", disjoint,
		" nested=", nested, " nil=", nil, " float=", floating, " identical=", identical, " cleanup=", cleanup)
	var passed := copied and width and disjoint and nested and nil and floating and identical and cleanup and refused
	print("FILE_DICTIONARY_KEYS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
