extends Node

const REPLY := "res://debug_payload_reply.txt"
const LIMIT := 65537

func _ready() -> void:
	EngineDebugger.register_message_capture("debugsnap", on_reply)
	if not EngineDebugger.is_active() or DisplayServer.get_name() != "headless":
		get_tree().quit(2)
		return

	var sample := [9007199254740993, {
		"nil": null,
		"nested": [PackedByteArray([0, 255]), PackedInt32Array([-2147483648, 2147483647]), "雪"],
	}]
	EngineDebugger.send_message("debugsnap:sample", sample)
	var oversized := PackedByteArray()
	oversized.resize(LIMIT)
	var nested: Variant = null
	for level in 12:
		nested = [nested]
	EngineDebugger.send_message("debugsnap:wrong_kind", [Vector2(1, 2)])
	EngineDebugger.send_message("debugsnap:too_deep", [nested])
	EngineDebugger.send_message("debugsnap:too_large", [oversized])
	EngineDebugger.send_message("debugsnap:check", [99])
	await get_tree().create_timer(12.0).timeout
	get_tree().quit()

func on_reply(message: String, data: Array) -> bool:
	if not message.ends_with("ack"):
		return false
	var output := FileAccess.open(REPLY, FileAccess.WRITE)
	if output == null:
		return false
	output.store_string("%s:%s" % [data[0], data[1]])
	output.close()
	return true
