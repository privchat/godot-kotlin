extends SceneTree

const STOCK := [WebRTCPeerConnection.STATE_NEW, WebRTCPeerConnection.GATHERING_STATE_NEW,
	WebRTCPeerConnection.SIGNALING_STATE_STABLE]
const MAXIMUM := [WebRTCPeerConnection.STATE_CLOSED, WebRTCPeerConnection.GATHERING_STATE_COMPLETE,
	WebRTCPeerConnection.SIGNALING_STATE_CLOSED]
const LIVE := [WebRTCPeerConnection.STATE_CONNECTED, WebRTCPeerConnection.GATHERING_STATE_COMPLETE,
	WebRTCPeerConnection.SIGNALING_STATE_HAVE_LOCAL_OFFER]
const WRAP := 4294967296


func _initialize() -> void:
	_probe.call_deferred()


func _states(peer: WebRTCPeerConnection) -> Array:
	return [peer.get_connection_state(), peer.get_gathering_state(), peer.get_signaling_state()]


func _observe(peer: WebRTCPeerConnection, values: Array) -> Array:
	peer.callv("configure_states", values)
	return _states(peer)


func _probe() -> void:
	var script := load("res://scripts/kotlin_webrtc_peer_states.kt") as Script
	var peer := WebRTCPeerConnectionExtension.new()
	if script != null:
		peer.set_script(script)
	if not peer.has_method("configure_states"):
		print("WEBRTC_PEER_ENUM_RESULT unavailable")
		quit(1)
		return
	var stock := _states(peer) == STOCK
	var exact := true
	for index in range(MAXIMUM.size()):
		for value in range(MAXIMUM[index] + 1):
			var values := LIVE.duplicate()
			values[index] = value
			exact = exact and _observe(peer, values) == values
	var csharp := "--csharp" in OS.get_cmdline_user_args()
	var refusals: Array[bool] = []
	if not csharp:
		for index in range(MAXIMUM.size()):
			for invalid in [WRAP + 1, 1 - WRAP, -1, MAXIMUM[index] + 1]:
				var values := LIVE.duplicate()
				var expected := LIVE.duplicate()
				values[index] = invalid
				expected[index] = STOCK[index]
				refusals.append(_observe(peer, values) == expected)
	var recovered := _observe(peer, LIVE) == LIVE
	peer.close()
	var closed := _states(peer) == [MAXIMUM[0], LIVE[1], MAXIMUM[2]]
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
	print("WEBRTC_PEER_ENUM_SHARED stock=", stock, " exact=", exact, " recovered=", recovered,
		" closed=", closed, " released=", released)
	print("WEBRTC_PEER_ENUM_REFUSALS ", "typed" if csharp else str(refusals))
	var passed := stock and exact and recovered and closed and released and (csharp or refusals.count(true) == 12)
	print("WEBRTC_PEER_ENUM_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
