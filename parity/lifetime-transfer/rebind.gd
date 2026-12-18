extends SceneTree

func _initialize() -> void:
	call_deferred("exercise")

func exercise() -> void:
	var store = load("res://scripts/@STORE@")
	var emitter := Node.new()
	emitter.set_script(store)
	root.add_child(emitter)
	var baseline := emitter.get_signal_connection_list("kotlin_ping").size()
	var failures := 0
	for i in 32:
		var receiver := Node.new()
		receiver.set_script(store)
		root.add_child(receiver)
		var id := receiver.get_instance_id()
		var cb := Callable(receiver, "kotlin_on_ping")
		if emitter.connect("kotlin_ping", cb, CONNECT_ONE_SHOT) != OK:
			failures += 1
		emitter.emit_signal("kotlin_ping", 1)
		emitter.emit_signal("kotlin_ping", 1)
		if receiver.call("kotlin_hits") != 1 or emitter.is_connected("kotlin_ping", cb):
			failures += 1
		if emitter.connect("kotlin_ping", cb, CONNECT_DEFERRED) != OK:
			failures += 1
		emitter.emit_signal("kotlin_ping", 1)
		await process_frame
		await process_frame
		if receiver.call("kotlin_hits") != 2:
			failures += 1
		emitter.emit_signal("kotlin_ping", 1)
		receiver.free()
		await process_frame
		if is_instance_id_valid(id) or emitter.get_signal_connection_list("kotlin_ping").size() != baseline:
			failures += 1
	emitter.free()
	print("REBIND cycles=32 baseline=", baseline, " failures=", failures)
	quit(int(failures != 0))
