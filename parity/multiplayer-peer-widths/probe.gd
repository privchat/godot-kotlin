extends SceneTree

const WRAP := 4294967296
const SAVED := [3, 7, 23, 43, 59]
const ZERO := [0, 0, 0, 0, 0]


func _initialize() -> void:
	_probe.call_deferred()


func _observe(peer: MultiplayerPeer, values: Array) -> Array:
	peer.callv("kotlin_set_packet_widths", values)
	return [peer.get_available_packet_count(), peer.get_packet_channel(), peer.get_packet_peer(),
		peer.get_transfer_channel(), peer.get_unique_id()]


func _observe_enums(peer: MultiplayerPeer, values: Array) -> Array:
	peer.callv("kotlin_set_packet_enums", values)
	return [peer.get_packet_mode(), peer.get_transfer_mode(), peer.get_connection_status()]


func _probe() -> void:
	var peer := MultiplayerPeerExtension.new()
	var script := load("res://scripts/kotlin_packet_peer.kt") as Script
	if script != null:
		peer.set_script(script)
	if not peer.has_method("kotlin_set_packet_widths"):
		print("MULTIPLAYER_PEER_WIDTHS_RESULT unavailable")
		quit(1)
		return
	var multiplayer := SceneMultiplayer.new()
	multiplayer.multiplayer_peer = peer
	var assigned := multiplayer.multiplayer_peer == peer
	var ordinary := _observe(peer, SAVED) == SAVED
	var maximum := [2147483647, 2147483647, 2147483647, 2147483647, 2147483647]
	var minimum := [-2147483648, -2147483648, -2147483648, -2147483648, -2147483648]
	var exact := _observe(peer, maximum) == maximum and _observe(peer, minimum) == minimum
	var zero := _observe(peer, ZERO) == ZERO
	var csharp := "--csharp" in OS.get_cmdline_user_args()
	var refusals := PackedStringArray()
	if not csharp:
		for shift in [WRAP, -WRAP]:
			for index in range(SAVED.size()):
				var given := SAVED.duplicate()
				given[index] += shift
				var expected := SAVED.duplicate()
				expected[index] = 0
				refusals.append(str(_observe(peer, given) == expected))
	var enum_exact := true
	for value in [0, 1, 2]:
		var controls := [value, (value + 1) % 3, (value + 2) % 3]
		enum_exact = enum_exact and _observe_enums(peer, controls) == controls
	var enum_refusals := PackedStringArray()
	if not csharp:
		for invalid in [WRAP + 1, -WRAP + 1, -1, 3]:
			for index in range(3):
				var invalid_values := [1, 2, 2]
				var defaults := invalid_values.duplicate()
				invalid_values[index] = invalid
				defaults[index] = 0
				enum_refusals.append(str(_observe_enums(peer, invalid_values) == defaults))
	var enum_recovered := _observe_enums(peer, [1, 2, 1]) == [1, 2, 1]
	var recovered := _observe(peer, SAVED) == SAVED
	multiplayer.multiplayer_peer = null
	var detached := multiplayer.multiplayer_peer == null and peer.peer_connected.get_connections().is_empty()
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
	print("MULTIPLAYER_PEER_WIDTHS_SHARED assigned=", assigned, " ordinary=", ordinary, " exact=", exact,
		" zero=", zero, " recovered=", recovered, " detached=", detached, " released=", released)
	print("MULTIPLAYER_PEER_ENUMS exact=", enum_exact, " recovered=", enum_recovered,
		" refusals=", "typed" if csharp else ",".join(enum_refusals))
	print("MULTIPLAYER_PEER_WIDTHS_REFUSALS ", "typed" if csharp else ",".join(refusals))
	var passed := assigned and ordinary and exact and zero and recovered and detached and released
	passed = passed and enum_exact and enum_recovered
	passed = passed and (csharp or (refusals.count("true") == 10 and enum_refusals.count("true") == 12))
	print("MULTIPLAYER_PEER_WIDTHS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
