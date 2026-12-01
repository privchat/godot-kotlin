extends SceneTree

const WRAP := 4294967296
const ORDINARY := [5, 29, 250, 3, 8192]
const ZERO := [0, 0, 0, 0, 0]


func _initialize() -> void:
	_probe.call_deferred()


func _observe(channel: WebRTCDataChannel, numbers: Array) -> Array:
	channel.callv("kotlin_configure_queries", numbers)
	return [channel.get_available_packet_count(), channel.get_id(), channel.get_max_packet_life_time(),
		channel.get_max_retransmits(), channel.get_buffered_amount()]


func _probe() -> void:
	var script := load("res://scripts/kotlin_webrtc_channel_widths.kt") as Script
	var channel := WebRTCDataChannelExtension.new()
	if script != null:
		channel.set_script(script)
	if not channel.has_method("kotlin_configure_queries"):
		print("WEBRTC_CHANNEL_WIDTHS_RESULT unavailable")
		quit(1)
		return
	var poll_ok: bool = channel.get_ready_state() == WebRTCDataChannel.STATE_OPEN 		and channel.poll() == OK and channel.call("kotlin_polls") == 1
	var ordinary := _observe(channel, ORDINARY) == ORDINARY
	var maximum := [2147483647, 2147483647, 2147483647, 2147483647, 2147483647]
	var minimum := [-2147483648, -2147483648, -2147483648, -2147483648, -2147483648]
	var signed := _observe(channel, maximum) == maximum and _observe(channel, minimum) == minimum
	var zero := _observe(channel, ZERO) == ZERO
	var sentinel := _observe(channel, [0, 29, -1, -1, 0]) == [0, 29, -1, -1, 0]
	var csharp := "--csharp" in OS.get_cmdline_user_args()
	var refusals := PackedStringArray()
	if not csharp:
		for shift in [WRAP, -WRAP]:
			for i in range(ORDINARY.size()):
				var given := ORDINARY.duplicate()
				given[i] += shift
				var expected := ORDINARY.duplicate()
				expected[i] = 0
				refusals.append(str(_observe(channel, given) == expected))
	var recovered := _observe(channel, ORDINARY) == ORDINARY
	channel.close()
	var closed := channel.get_ready_state() == WebRTCDataChannel.STATE_CLOSED
	var witness: WeakRef = weakref(channel)
	channel = null
	if csharp:
		var gc := Node.new()
		gc.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _frame in range(3):
			gc.call("CollectWrappers")
			await process_frame
		gc.free()
	await process_frame
	var released := witness.get_ref() == null
	print("WEBRTC_CHANNEL_WIDTHS_SHARED poll=", poll_ok, " ordinary=", ordinary, " signed=", signed,
		" zero=", zero, " sentinel=", sentinel, " recovered=", recovered, " closed=", closed, " released=", released)
	print("WEBRTC_CHANNEL_WIDTHS_REFUSALS ", "typed" if csharp else ",".join(refusals))
	var passed := poll_ok and ordinary and signed and zero and sentinel and recovered and closed and released
	passed = passed and (csharp or refusals.count("true") == 10)
	print("WEBRTC_CHANNEL_WIDTHS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
