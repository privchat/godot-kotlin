extends SceneTree

const WRAP := 4294967296


func _initialize() -> void:
	_probe.call_deferred()


func _observe(peer: WebRTCPeerConnection, command: int, reply: int) -> Array:
	peer.call("configure_commands", reply)
	var actual: int
	match command:
		0:
			actual = peer.create_offer()
		1:
			actual = peer.set_remote_description("offer", "sdp-远端")
		2:
			actual = peer.set_local_description("answer", "sdp-本地")
		3:
			actual = peer.add_ice_candidate("audio", -2147483648, "candidate:test")
		_:
			actual = peer.poll()
	return [actual, peer.call("command_trace")]


func _probe() -> void:
	var script := load("res://scripts/kotlin_webrtc_peer_states.kt") as Script
	var peer := WebRTCPeerConnectionExtension.new()
	if script != null:
		peer.set_script(script)
	if not peer.has_method("configure_commands"):
		print("WEBRTC_PEER_COMMAND_ENUM_RESULT unavailable")
		quit(1)
		return
	var csharp := "--csharp" in OS.get_cmdline_user_args()
	var expected := ["offer", "remote:offer:sdp-远端", "local:answer:sdp-本地", "ice:audio:-2147483648:candidate:test", "poll"]
	var stock := true
	var exact := true
	var recovered := true
	var refusals: Array[bool] = []
	for command in expected.size():
		stock = _observe(peer, command, OK) == [OK, expected[command]] and stock
		for legal in [FAILED, ERR_BUSY, ERR_PRINTER_ON_FIRE]:
			exact = _observe(peer, command, legal) == [legal, expected[command]] and exact
		if not csharp:
			for invalid in [WRAP, -WRAP, WRAP + ERR_BUSY, -1, ERR_PRINTER_ON_FIRE + 1]:
				refusals.append(_observe(peer, command, invalid) == [FAILED, expected[command]])
		recovered = _observe(peer, command, OK) == [OK, expected[command]] and recovered
	peer.close()
	var witness: WeakRef = weakref(peer)
	peer = null
	if csharp:
		var gc := Node.new()
		gc.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _frame in range(3):
			gc.call("CollectWrappers")
			await process_frame
		gc.free()
	await process_frame
	var released := witness.get_ref() == null
	print("WEBRTC_PEER_COMMAND_ENUM_SHARED stock=", stock, " exact=", exact, " recovered=", recovered, " released=", released)
	print("WEBRTC_PEER_COMMAND_ENUM_REFUSALS ", "typed" if csharp else str(refusals))
	var passed := stock and exact and recovered and released and (csharp or refusals.count(true) == 25)
	print("WEBRTC_PEER_COMMAND_ENUM_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
