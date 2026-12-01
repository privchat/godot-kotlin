extends SceneTree

func _initialize() -> void:
	_probe.call_deferred()


func _probe() -> void:
	var csharp := "--csharp" in OS.get_cmdline_user_args()
	var path := "res://scripts/MultiplayerAdmissionReference.cs" if csharp else "res://scripts/kotlin_packet_peer.kt"
	var script := load(path) as Script
	var peer := MultiplayerPeerExtension.new()
	peer.set_script(script)
	if not peer.has_method("kotlin_set_packet_error"):
		print("MULTIPLAYER_PACKET_ERRORS_RESULT failures=1")
		quit(1)
		return

	var packet := PackedByteArray([0, 137, 255, 47])
	var valid_results := []
	for value in [OK, ERR_UNAUTHORIZED, ERR_PRINTER_ON_FIRE]:
		peer.call("kotlin_set_packet_error", value)
		valid_results.append(peer.put_packet(packet))
	var invalid_results := []
	if not csharp:
		for value in [4294967296, -4294967296, 4294967300, -4294967292, -1, 49]:
			peer.call("kotlin_set_packet_error", value)
			invalid_results.append(peer.put_packet(packet))
	peer.call("kotlin_set_packet_error", OK)
	var recovered := peer.put_packet(packet) == OK
	var calls: bool = peer.call("kotlin_packet_calls") == 4 + invalid_results.size()
	var payload: bool = peer.call("kotlin_last_packet") == packet

	var witness: WeakRef = weakref(peer)
	peer = null
	if csharp:
		var helper := Node.new()
		helper.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _frame in range(3):
			helper.call("CollectWrappers")
			await process_frame
		helper.free()
	await process_frame
	var released := witness.get_ref() == null
	var valid := valid_results == [OK, ERR_UNAUTHORIZED, ERR_PRINTER_ON_FIRE]
	var refused := csharp or invalid_results == [FAILED, FAILED, FAILED, FAILED, FAILED, FAILED]
	var passed: bool = valid and calls and payload and released and recovered and refused
	print("MULTIPLAYER_PACKET_ERRORS_SHARED valid=", valid, " payload=", payload,
		" recovered=", recovered, " calls=", calls, " released=", released)
	print("MULTIPLAYER_PACKET_ERRORS_INVALID ", invalid_results)
	print("MULTIPLAYER_PACKET_ERRORS_REFUSALS ",
		"typed" if csharp else str(invalid_results.map(func(value: int) -> bool: return value == FAILED)))
	print("MULTIPLAYER_PACKET_ERRORS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
