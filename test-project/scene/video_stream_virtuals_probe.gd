extends Node

var failures := 0


func _ready() -> void:
	_exercise()
	print("VIDEO_STREAM_VIRTUALS_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "video_stream_virtuals_probe", failures)


func _exercise() -> void:
	var stream_script := load("res://scripts/kotlin_probe_video_stream.kt") as Script
	var playback_script := load("res://scripts/kotlin_probe_video_playback.kt") as Script
	if stream_script == null or playback_script == null:
		_check(false, "load Kotlin video scripts")
		return
	var stream := VideoStream.new()
	var playback := VideoStreamPlayback.new()
	stream.set_script(stream_script)
	playback.set_script(playback_script)
	if not stream.has_method(&"kotlin_set_playback") or not playback.has_method(&"kotlin_set_texture"):
		_check(false, "attach Kotlin video scripts")
		return

	var texture := PlaceholderTexture2D.new()
	texture.size = Vector2(4, 2)
	playback.call("kotlin_set_texture", texture.get_instance_id())
	stream.call("kotlin_set_playback", playback.get_instance_id())

	# Assigning the stream outside the tree exercises the synchronous path without installing an audio callback.
	var player := VideoStreamPlayer.new()
	player.audio_track = 2
	var playback_ref := weakref(playback)
	player.stream = stream
	playback = null
	_check(stream.call("kotlin_playback_requests") == 1, "instantiate once")
	var active := playback_ref.get_ref() as VideoStreamPlayback
	_check(active != null, "player retains the playback")
	if active != null:
		_check(active.call("kotlin_state") == "track=2 seeks=0.0 pauses=1 channels=1 textures=1",
			"initial engine calls: %s" % active.call("kotlin_state"))
		_check(player.get_stream_length() == 8.0, "player forwards length")
		_check(player.get_video_texture() == texture, "player forwards the exact texture")
		player.stream_position = 1.25
		_check(player.stream_position == 1.25, "seek and position round trip")
		player.audio_track = 4
		player.paused = true
		_check(active.call("kotlin_state") == "track=4 seeks=1.25 pauses=2 channels=1 textures=2",
			"playback received reconfiguration: %s" % active.call("kotlin_state"))
		active = null
	player.stream = null
	_check(playback_ref.get_ref() == null, "clearing the stream releases playback")
	_check(player.get_video_texture() == null and player.get_stream_length() == 0.0,
		"cleared player returns its defaults")
	player.free()


func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("VIDEO_STREAM_VIRTUALS_FAIL ", detail)
