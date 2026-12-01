extends SceneTree


func _initialize() -> void:
	_probe.call_deferred()


func _probe() -> void:
	var path := "user://dictionary-mixed-values-%d.var" % OS.get_process_id()
	var writer := FileAccess.open(path, FileAccess.WRITE)
	if writer == null:
		print("DICTIONARY_MIXED_VALUES fixture_failed")
		quit(1)
		return
	var cell: Dictionary[String, Variant] = {
		"number": -0.0,
		"named": &"tag",
		"parts": [Vector2(0.1, -0.0), PackedInt32Array([11])],
	}
	var snapshots: Dictionary[String, Variant] = {
		"direct": cell,
		"within_array": [cell],
		"nested": {"child": cell},
		"strict_nan": {"float": NAN},
	}
	writer.store_var(snapshots)
	writer.close()
	var script := load("res://scripts/kotlin_file_dictionary_identity.kt") as Script
	if script == null or not script.can_instantiate():
		DirAccess.remove_absolute(path)
		print("DICTIONARY_MIXED_VALUES script_unavailable")
		quit(1)
		return
	var probe := script.new() as Node
	var trace: String = probe.call("verify_mixed_values", path)
	probe.free()
	var cleaned := DirAccess.remove_absolute(path) == OK
	print("DICTIONARY_MIXED_VALUES ", trace, " fixture_removed=", cleaned)
	quit(0 if cleaned and trace == "direct=true order=true array=true nested=true strict=true nan=true missing=true" else 1)
