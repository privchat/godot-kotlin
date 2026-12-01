extends SceneTree

func _initialize() -> void:
	var buffer := StreamPeerBuffer.new()
	var node := Node.new()
	var key := InputEventKey.new()
	buffer.call("put_8", 255)
	buffer.call("put_u16", 65536)
	node.call("set_process_priority", 0x100000003)
	key.call("set_unicode", 0x10001f680)
	buffer.seek(0)
	var narrow := buffer.get_8() == -1 and buffer.get_u16() == 0
	var signed32 := node.process_priority == 3
	var char32 := key.unicode == 0x1f680
	print("NATIVE_ENGINE_WIDTH_BASELINE small=", narrow, " signed32=", signed32, " char32=", char32)
	node.free()
	quit(0 if narrow and signed32 and char32 else 1)
