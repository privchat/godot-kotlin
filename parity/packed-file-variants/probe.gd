extends SceneTree

const SOURCE := "res://scripts/kotlin_packed_file_variants.kt"

func _initialize() -> void:
	_probe.call_deferred()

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
		[1, "ordinary", null],
	]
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
		var last: Variant = reader.get_var()
		ordinary = typeof(last) == TYPE_ARRAY and last == entries.back() and reader.get_position() == reader.get_length()
		reader.close()
	var source_removed := DirAccess.remove_absolute(source) == OK
	var target_removed := DirAccess.remove_absolute(target) == OK
	var reference: WeakRef = weakref(copy)
	copy.free()
	var cleanup := reference.get_ref() == null and source_removed and target_removed
	var snapshot: bool = status == "typed=true ordinary=true"
	print("PACKED_FILE_VARIANTS_SHARED kinds=", packed, " values=", values, " nested=", nested,
		" ordinary=", ordinary, " identical=", identical, " snapshot=", snapshot, " cleanup=", cleanup)
	var passed := packed and values and nested and ordinary and identical and snapshot and cleanup
	print("PACKED_FILE_VARIANTS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
