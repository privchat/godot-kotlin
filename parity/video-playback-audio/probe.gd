extends SceneTree


func _initialize() -> void:
	_probe.call_deferred()


func _collect_wrappers() -> void:
	var path := "res://scripts/BuildProfileLifetime.cs"
	if ResourceLoader.exists(path):
		var helper := Node.new()
		helper.set_script(load(path))
		for _frame in range(3):
			helper.call("CollectWrappers")
			await process_frame
		helper.free()
	await process_frame


func _probe() -> void:
	var playback_script := load("res://scripts/kotlin_probe_video_playback.kt") as Script
	var stream_script := load("res://scripts/kotlin_probe_video_stream.kt") as Script
	var playback := playback_script.new() as VideoStreamPlayback if playback_script and playback_script.can_instantiate() else null
	var stream := stream_script.new() as VideoStream if stream_script and stream_script.can_instantiate() else null
	if playback == null or stream == null:
		print("VIDEO_PLAYBACK_AUDIO_RESULT failures=1")
		quit(1)
		return
	playback.call("kotlin_enable_audio")
	var playback_id := playback.get_instance_id()
	var stream_id := stream.get_instance_id()
	var without_player: bool = playback.call("kotlin_submit_fixture_audio") == -1
	var empty: bool = playback.call("kotlin_submit_empty_audio") == 0
	stream.call("kotlin_set_playback", playback_id)
	# An off-tree player installs the resampler writer without an audio-server consumer.
	var player := VideoStreamPlayer.new()
	player.stream = stream
	var mix_rate: bool = playback.call("kotlin_mix_rate_requests") == 1
	var frames: bool = playback.call("kotlin_submit_fixture_audio") == 3
	playback = null
	player.stream = null
	player.free()
	stream = null
	await _collect_wrappers()
	var cleaned := not is_instance_id_valid(playback_id) and not is_instance_id_valid(stream_id)
	var passed := without_player and empty and mix_rate and frames and cleaned
	print("VIDEO_PLAYBACK_AUDIO_SHARED unattached=", without_player, " empty=", empty,
		" mix_rate_callback=", mix_rate, " frames_consumed=", frames, " cleanup=", cleaned)
	print("VIDEO_PLAYBACK_AUDIO_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
