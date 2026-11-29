extends SceneTree

const SOURCE := "res://scripts/kotlin_packed_file_variants.kt"

func _initialize() -> void:
	_probe.call_deferred()

func _check_key_refusal(copy: Node, path: String) -> bool:
	var refused: bool = copy.call("rejects_invalid_keys", path)
	var reader := FileAccess.open(path, FileAccess.READ)
	if reader == null:
		return false
	var preserved: bool = reader.get_var() == {PackedStringArray(["β"]): "kept"} \
		and reader.get_position() == reader.get_length()
	reader.close()
	var cleaned := DirAccess.remove_absolute(path) == OK
	print("PACKED_FILE_KEYS_KOTLIN refused=", refused, " preserved=", preserved, " cleaned=", cleaned)
	return refused and preserved and cleaned

func _probe() -> void:
	var script := load(SOURCE) as Script
	var copy := script.new() as Node if script and script.can_instantiate() else null
	if copy == null:
		print("PACKED_FILE_VARIANTS_RESULT failures=1 mount=false")
		quit(1)
		return
	var entries: Array = [
		PackedByteArray([0, 255]), PackedInt32Array([-2147483648, 2147483647]),
		PackedInt64Array([-9223372036854775807 - 1, 9223372036854775807]),
		PackedFloat32Array([-1.25, 0.75]), PackedFloat64Array([-1.0000000001, 0.0000000001]),
		PackedStringArray(["雪", "", "alpha"]), PackedVector2Array([Vector2(1.5, -2.5)]),
		PackedVector3Array([Vector3(-1.0, 0.5, 2.0)]), PackedColorArray([Color(0.25, 0.5, 0.75, 1.0)]),
		PackedVector4Array([Vector4(0.5, -2.0, 3.0, 4.0)]),
		{"child": [PackedByteArray([128]), {"rows": [PackedFloat32Array(), PackedStringArray(["β"])]}]},
	]
	var negative_zero := PackedByteArray([0, 0, 0, 128]).decode_float(0)
	var nan32 := PackedByteArray([1, 0, 192, 127]).decode_float(0)
	var nan64 := PackedByteArray([1, 0, 0, 0, 0, 0, 248, 127]).decode_double(0)
	var packed_keys: Dictionary = {}
	for index in range(10):
		packed_keys[entries[index]] = index
	packed_keys[PackedByteArray([1])] = "bytes"
	packed_keys[PackedInt32Array([1])] = "int32"
	packed_keys[PackedInt64Array([1])] = "int64"
	packed_keys[PackedByteArray()] = "empty_bytes"
	packed_keys[PackedInt32Array()] = "empty_int32"
	packed_keys[PackedFloat32Array([negative_zero, nan32])] = "float32_zeros"
	packed_keys[PackedFloat64Array([negative_zero, nan64])] = "float64_zeros"
	var typed: Dictionary[PackedInt32Array, PackedStringArray] = {PackedInt32Array([17]): PackedStringArray(["β"])}
	packed_keys["typed"] = typed
	entries.append(packed_keys)
	entries.append([1, "ordinary", null])
	var scope := "user://packed-file-variants-%s" % OS.get_process_id()
	var source := scope + "-source.bin"
	var target := scope + "-target.bin"
	var writer := FileAccess.open(source, FileAccess.WRITE)
	if writer == null:
		copy.free()
		print("PACKED_FILE_VARIANTS_RESULT failures=1 fixture=false")
		quit(1)
		return
	for entry in entries:
		writer.store_var(entry)
	writer.close()
	var status: Variant = copy.call("copy_variants", source, target)
	var original := FileAccess.get_file_as_bytes(source)
	var identical := not original.is_empty() and original == FileAccess.get_file_as_bytes(target)
	var reader := FileAccess.open(target, FileAccess.READ)
	var packed := reader != null
	var values := reader != null
	var nested := false
	var ordinary := false
	var keyed := false
	if reader != null:
		for index in range(10):
			var value: Variant = reader.get_var()
			packed = packed and typeof(value) == typeof(entries[index])
			values = values and value == entries[index]
		var dict := reader.get_var() as Dictionary
		var list := dict.get("child", []) as Array
		if list.size() == 2:
			var rows := list[1].get("rows", []) as Array
			nested = typeof(list[0]) == TYPE_PACKED_BYTE_ARRAY and list[0] == PackedByteArray([128]) \
				and rows.size() == 2 and typeof(rows[0]) == TYPE_PACKED_FLOAT32_ARRAY and rows[0].is_empty() \
				and typeof(rows[1]) == TYPE_PACKED_STRING_ARRAY and rows[1] == PackedStringArray(["β"])
		var copied_keys := reader.get_var() as Dictionary
		keyed = copied_keys.size() == 18
		for index in range(10):
			keyed = keyed and copied_keys.get(entries[index]) == index
		var typed_keys := copied_keys.get("typed", {}) as Dictionary
		keyed = keyed and copied_keys.get(PackedByteArray([1])) == "bytes" \
			and copied_keys.get(PackedInt32Array([1])) == "int32" and copied_keys.get(PackedInt64Array([1])) == "int64" \
			and copied_keys.get(PackedByteArray()) == "empty_bytes" and copied_keys.get(PackedInt32Array()) == "empty_int32" \
			and copied_keys.get(PackedFloat32Array([0.0, NAN])) == "float32_zeros" \
			and copied_keys.get(PackedFloat64Array([0.0, NAN])) == "float64_zeros" \
			and typed_keys.get_typed_key_builtin() == TYPE_PACKED_INT32_ARRAY \
			and typed_keys.get_typed_value_builtin() == TYPE_PACKED_STRING_ARRAY \
			and typed_keys.get(PackedInt32Array([17])) == PackedStringArray(["β"])
		var last: Variant = reader.get_var()
		ordinary = typeof(last) == TYPE_ARRAY and last == entries.back() and reader.get_position() == reader.get_length()
		reader.close()
	var refused := true
	if SOURCE.get_extension() == "kt":
		refused = _check_key_refusal(copy, scope + "-invalid.bin")
	var source_removed := DirAccess.remove_absolute(source) == OK
	var target_removed := DirAccess.remove_absolute(target) == OK
	var reference: WeakRef = weakref(copy)
	copy.free()
	var cleanup := reference.get_ref() == null and source_removed and target_removed
	var snapshot: bool = status == "typed=true ordinary=true keys=true"
	print("PACKED_FILE_VARIANTS_SHARED kinds=", packed, " values=", values, " nested=", nested,
		" ordinary=", ordinary, " keyed=", keyed, " identical=", identical, " snapshot=", snapshot, " cleanup=", cleanup)
	var passed := packed and values and nested and ordinary and keyed and identical and snapshot and cleanup and refused
	print("PACKED_FILE_VARIANTS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
