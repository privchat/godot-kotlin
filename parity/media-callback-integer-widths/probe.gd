extends SceneTree


func _initialize() -> void:
	_probe.call_deferred()


func _has_resampler(channel_count: int) -> bool:
	var playback_script := load("res://scripts/kotlin_probe_video_playback.kt") as Script
	var stream_script := load("res://scripts/kotlin_probe_video_stream.kt") as Script
	var playback := playback_script.new() as VideoStreamPlayback
	var stream := stream_script.new() as VideoStream
	playback.call("kotlin_set_audio_channels", channel_count)
	stream.call("kotlin_set_playback", playback.get_instance_id())
	# Off-tree: setup follows VideoStreamPlayer.set_stream without an audio consumer.
	var player := VideoStreamPlayer.new()
	player.stream = stream
	var setup: bool = playback.call("kotlin_mix_rate_requests") == 1
	player.stream = null
	player.free()
	return setup


func _probe() -> void:
	var script := load("res://scripts/kotlin_probe_audio_playback.kt") as Script
	var playback := script.new() as AudioStreamPlayback
	var values := [3, -2147483648, 2147483647, 4294967297, -4294967295]
	var loop_counts := []
	for value in values:
		playback.call("kotlin_set_loop_count", value)
		loop_counts.append(playback.get_loop_count())

	var video_setup := []
	for channels in [0, 1, 2, 4, 6, 8, 4294967297, -4294967295]:
		video_setup.append(_has_resampler(channels))
	var loop_passed := loop_counts == [3, -2147483648, 2147483647, 0, 0]
	var video_passed := video_setup == [false, true, true, true, true, true, false, false]
	print("MEDIA_CALLBACK_WIDTH_LOOPS ", loop_counts)
	print("MEDIA_CALLBACK_WIDTH_VIDEO ", video_setup)
	print("MEDIA_CALLBACK_WIDTH_RESULT loops=", loop_passed, " video=", video_passed)
	quit(0 if loop_passed and video_passed else 1)
