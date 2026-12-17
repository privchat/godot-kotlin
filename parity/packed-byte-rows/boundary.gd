extends SceneTree

func _initialize() -> void:
	_run.call_deferred()

func _run() -> void:
	var resource: Resource = load("res://scripts/kotlin_packed_byte_rows.kt").new()
	var state := GLTFState.new()
	for size in [0, 1, 255, 256, 257, 65536]:
		var data := PackedByteArray()
		data.resize(size)
		for i in size:
			data[i] = (i * 137 + 255) & 255
		var rows: Array[PackedByteArray] = [data]
		var expected := data.duplicate()
		resource.set("chunks", rows)
		resource.call("apply_chunks", state)
		rows[0].fill(0)
		var saved := state.get_buffers()
		if saved.size() != 1 or saved[0] != expected or resource.get("chunks") != [expected]:
			quit(1)
			return
		saved[0].fill(1)
		if resource.get("chunks") != [expected]:
			quit(1)
			return
		print("BYTE_BOUNDARY size=", size, " exact=true independent=true")
	var before = resource.get("chunks")
	var oversized := PackedByteArray()
	oversized.resize(65537)
	var invalid: Array[PackedByteArray] = [oversized]
	resource.set("chunks", invalid)
	if resource.get("chunks") != before:
		quit(1)
		return
	print("BYTE_BOUNDARY size=65537 refused=true preserved=true")
	quit()
