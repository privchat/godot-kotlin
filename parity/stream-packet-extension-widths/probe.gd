extends SceneTree

const WRAP := 4294967296


func _initialize() -> void:
	_probe.call_deferred()


func _observe(packet: PacketPeer, stream: StreamPeer, counts: Array) -> Array:
	packet.call("kotlin_set_available", counts[0])
	stream.call("kotlin_set_available", counts[1])
	return [packet.get_available_packet_count(), stream.get_available_bytes()]


func _probe() -> void:
	var packet := PacketPeerExtension.new()
	var stream := StreamPeerExtension.new()
	packet.set_script(load("res://scripts/kotlin_packet_extension_width.kt"))
	stream.set_script(load("res://scripts/kotlin_stream_extension_width.kt"))
	if not packet.has_method("kotlin_set_available") or not stream.has_method("kotlin_set_available"):
		print("PEER_EXTENSION_WIDTHS_RESULT unavailable")
		quit(1)
		return
	var ordinary := _observe(packet, stream, [7, 4096]) == [7, 4096]
	var zero := _observe(packet, stream, [0, 0]) == [0, 0]
	var maximum := [2147483647, 2147483647]
	var minimum := [-2147483648, -2147483648]
	var signed := _observe(packet, stream, maximum) == maximum and _observe(packet, stream, minimum) == minimum
	var csharp := "--csharp" in OS.get_cmdline_user_args()
	var refusals := PackedStringArray()
	if not csharp:
		for shift in [WRAP, -WRAP]:
			refusals.append(str(_observe(packet, stream, [shift + 7, 4096]) == [0, 4096]))
			refusals.append(str(_observe(packet, stream, [7, shift + 4096]) == [7, 0]))
	var recovered := _observe(packet, stream, [7, 4096]) == [7, 4096]
	var packet_ref: WeakRef = weakref(packet)
	var stream_ref: WeakRef = weakref(stream)
	packet = null
	stream = null
	if csharp:
		var gc := Node.new()
		gc.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _frame in range(3):
			gc.call("CollectWrappers")
			await process_frame
		gc.free()
	await process_frame
	var released := packet_ref.get_ref() == null and stream_ref.get_ref() == null
	print("PEER_EXTENSION_WIDTHS_SHARED ordinary=", ordinary, " zero=", zero, " signed=", signed,
		" recovered=", recovered, " released=", released)
	print("PEER_EXTENSION_WIDTHS_REFUSALS ", "typed" if csharp else ",".join(refusals))
	var passed := ordinary and zero and signed and recovered and released
	passed = passed and (csharp or refusals.count("true") == 4)
	print("PEER_EXTENSION_WIDTHS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
