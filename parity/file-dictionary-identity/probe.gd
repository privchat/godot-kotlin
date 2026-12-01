extends SceneTree


func _initialize() -> void:
	_probe.call_deferred()


func _probe() -> void:
	var path := "user://dictionary-value-identity-%d.var" % OS.get_process_id()
	var writer := FileAccess.open(path, FileAccess.WRITE)
	if writer == null:
		print("DICTIONARY_VALUE_IDENTITY fixture_failed")
		quit(1)
		return
	var unrelated := Node.new()
	unrelated.name = "EqualName"
	var source := Node.new()
	source.name = unrelated.name
	var nodes: Dictionary[String, Node] = {"saved": source, "null": null}
	var assets: Dictionary[String, Resource] = {"saved": Resource.new()}
	writer.store_var(nodes, true)
	writer.store_var(assets, true)
	writer.close()
	source.free()
	var script := load("res://scripts/kotlin_file_dictionary_identity.kt") as Script
	var probe := script.new() as Node
	var trace: String = probe.call("verify_values", path, unrelated)
	probe.free()
	unrelated.free()
	var cleaned := DirAccess.remove_absolute(path) == OK
	print("DICTIONARY_VALUE_IDENTITY ", trace, " fixture_removed=", cleaned)
	quit(0 if cleaned and trace == "borrowed=true retained=true distinct=true nil=true owned=true released=true" else 1)
