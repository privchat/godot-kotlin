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


func _at_mix_rate(playback_script: Script, stream_script: Script, rate: int) -> int:
	var playback := playback_script.new() as VideoStreamPlayback
	var stream := stream_script.new() as VideoStream
	playback.call("kotlin_enable_audio")
	playback.call("kotlin_set_fixture_mix_rate", rate)
	stream.call("kotlin_set_playback", playback.get_instance_id())
	var player := VideoStreamPlayer.new()
	player.buffering_msec = 500
	player.stream = stream
	var samples := PackedFloat32Array()
	samples.resize(10000)
	var accepted := playback.mix_audio(samples.size(), samples)
	player.stream = null
	player.free()
	return accepted if playback.call("kotlin_mix_rate_requests") == 1 else -1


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
	var baseline_rate := int(AudioServer.get_mix_rate())
	var low_frames := _at_mix_rate(playback_script, stream_script, 8000)
	var engine_frames := _at_mix_rate(playback_script, stream_script, baseline_rate)
	var low_recovered := _at_mix_rate(playback_script, stream_script, 8000) == low_frames
	var legal_width := low_frames > 0 and low_frames < engine_frames and low_recovered
	var refusal := true
	if not playback_script.resource_path.ends_with(".cs"):
		var wide_positive := _at_mix_rate(playback_script, stream_script, 4294975296)
		var wide_negative := _at_mix_rate(playback_script, stream_script, -4294959296)
		refusal = wide_positive == engine_frames and wide_negative == engine_frames
		print("VIDEO_MIX_RATE_KOTLIN positive=", wide_positive, " negative=", wide_negative,
			" fallback=", engine_frames, " passed=", refusal)
	print("VIDEO_PLAYBACK_AUDIO_RATE low=", low_frames, " output=", engine_frames, " recovered=", low_recovered)
	var passed := without_player and empty and mix_rate and frames and cleaned and legal_width and refusal
	print("VIDEO_PLAYBACK_AUDIO_SHARED unattached=", without_player, " empty=", empty,
		" mix_rate_callback=", mix_rate, " frames_consumed=", frames, " cleanup=", cleaned)
	print("VIDEO_PLAYBACK_AUDIO_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
