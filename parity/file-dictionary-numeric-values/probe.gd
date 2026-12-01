extends SceneTree


func _initialize() -> void:
	_probe.call_deferred()


func _probe() -> void:
	var path := "user://dictionary-numeric-values-%d.var" % OS.get_process_id()
	var writer := FileAccess.open(path, FileAccess.WRITE)
	if writer == null:
		print("DICTIONARY_NUMERIC_VALUES fixture_failed")
		quit(1)
		return
	var scalar: Dictionary[String, float] = {"zero": 0.0, "nan": NAN, "decimal": 0.1}
	var math: Dictionary[String, Variant] = {"vector": Vector2(0.1, -0.0), "nan_vector": Vector2(NAN, 0.0), "color": Color(0.1, 0.2, 0.3, 1.0)}
	writer.store_var(scalar)
	writer.store_var(math)
	var packed: Dictionary[String, Variant] = {
		"float32": PackedFloat32Array([0.0, NAN, 0.1]),
		"float64": PackedFloat64Array([0.0, NAN, 0.1]),
		"int32": PackedInt32Array([10]),
		"text": "石🧪",
		"name": &"wire",
		"empty": "",
		"nested": [[0.0, Vector2(0.1, -0.0), PackedInt32Array([11])]],
		"nested_name": [&"strict"],
		"nested_nan": [NAN],
		"vector2": PackedVector2Array([Vector2(0.1, -0.0)]),
	}
	writer.store_var(packed)
	writer.close()
	var script := load("res://scripts/kotlin_file_dictionary_identity.kt") as Script
	if script == null or not script.can_instantiate():
		DirAccess.remove_absolute(path)
		print("DICTIONARY_NUMERIC_VALUES script_unavailable")
		quit(1)
		return
	var probe := script.new() as Node
	var trace: String = probe.call("verify_numeric_values", path)
	probe.free()
	var cleaned := DirAccess.remove_absolute(path) == OK
	print("DICTIONARY_NUMERIC_VALUES ", trace, " fixture_removed=", cleaned)
	quit(0 if cleaned and trace == "nested_array=true string_like=true packed_width=true packed_types=true packed_vectors=true zeros=true nan=true width=true math=true distinct=true" else 1)
