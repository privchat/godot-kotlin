extends SceneTree


func _initialize() -> void:
	_probe.call_deferred()


func _probe() -> void:
	var audio: AudioStreamPlayback = load("res://scripts/kotlin_probe_audio_playback.kt").new()
	var video: VideoStreamPlayback = load("res://scripts/kotlin_probe_video_playback.kt").new()
	var stream: VideoStream = load("res://scripts/kotlin_probe_video_stream.kt").new()
	var player := VideoStreamPlayer.new()
	var ids := PackedInt64Array([audio.get_instance_id(), video.get_instance_id(), stream.get_instance_id()])
	stream.call("kotlin_set_playback", video.get_instance_id())
	player.stream = stream
	var route := player.get_stream_length() == 8.0
	audio.seek(2.25)
	player.stream_position = 1.75
	var ordinary := audio.get_playback_position() == 2.25 and player.get_stream_position() == 1.75
	var helpers := "res://scripts/BuildProfileLifetime.cs"
	var csharp := ResourceLoader.exists(helpers)
	var audio_refused: Array[bool] = []
	var video_refused: Array[bool] = []
	if not csharp:
		for invalid: float in [INF, -INF, NAN]:
			audio.seek(invalid)
			player.stream_position = invalid
			audio_refused.append(audio.get_playback_position() == 0.0)
			video_refused.append(player.get_stream_position() == 0.0)
	audio.seek(3.5)
	player.stream_position = 4.25
	var recovered := audio.get_playback_position() == 3.5 and player.get_stream_position() == 4.25
	player.stream = null
	var detached := player.get_stream_position() == 0.0
	player.free()
	audio = null
	video = null
	stream = null
	if csharp:
		var lifetime := Node.new()
		lifetime.set_script(load(helpers))
		for _frame in range(3):
			lifetime.call("CollectWrappers")
			await process_frame
		lifetime.free()
	await process_frame
	var released := true
	for id in ids:
		released = not is_instance_id_valid(id) and released
	print("MEDIA_POSITION_SHARED route=", route, " ordinary=", ordinary, " recovered=", recovered,
		" detached=", detached, " released=", released)
	if not csharp:
		print("MEDIA_POSITION_KOTLIN audio=", audio_refused, " video=", video_refused)
	var passed := route and ordinary and recovered and detached and released
	passed = passed and (csharp or (audio_refused == [true, true, true] and video_refused == [true, true, true]))
	quit(0 if passed else 1)
