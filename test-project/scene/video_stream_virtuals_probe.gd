extends Node

var failures := 0


func _ready() -> void:
	await _exercise()
	print("VIDEO_STREAM_VIRTUALS_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "video_stream_virtuals_probe", failures)


func _exercise() -> void:
	var stream_script := load("res://scripts/kotlin_probe_video_stream.kt") as Script
	var playback_script := load("res://scripts/kotlin_probe_video_playback.kt") as Script
	if stream_script == null or playback_script == null:
		_check(false, "load video scripts")
		return
	var stream := VideoStream.new()
	var playback := VideoStreamPlayback.new()
	stream.set_script(stream_script)
	playback.set_script(playback_script)
	if not stream.has_method(&"kotlin_set_playback") or not playback.has_method(&"kotlin_set_texture"):
		_check(false, "attach video scripts")
		return

	var texture := PlaceholderTexture2D.new()
	texture.size = Vector2(4, 2)
	playback.call("kotlin_set_texture", texture.get_instance_id())
	stream.call("kotlin_set_playback", playback.get_instance_id())

	# Assigning the stream outside the tree exercises the synchronous path without installing an audio callback.
	var player := VideoStreamPlayer.new()
	player.audio_track = 2
	var playback_ref: WeakRef = weakref(playback)
	player.stream = stream
	playback = null
	_check(stream.call("kotlin_playback_requests") == 1, "instantiate once")
	var active := playback_ref.get_ref() as VideoStreamPlayback
	_check(active != null, "player retains the playback")
	if active != null:
		_check(active.call("kotlin_state") == "script=KotlinProbeVideoPlayback track=2 seeks=0.0 pauses=1 channels=1 textures=1",
			"initial engine calls: %s" % active.call("kotlin_state"))
		_check(player.get_stream_length() == 8.0, "player forwards length")
		_check(player.get_video_texture() == texture, "player forwards the exact texture")
		player.stream_position = 1.25
		_check(player.stream_position == 1.25, "seek and position round trip")
		player.audio_track = 4
		_exercise_update(player, active)
		_check(active.call("kotlin_state") == "script=KotlinProbeVideoPlayback track=4 seeks=1.25 pauses=2 channels=1 textures=2",
			"playback received reconfiguration: %s" % active.call("kotlin_state"))
		active = null
	player.stream = null
	var released := playback_ref.get_ref() == null
	if playback_script.resource_path.get_extension() == "kt":
		_check(released, "clearing the stream releases playback")
	print("VIDEO_STREAM_VIRTUALS_RELEASE immediate=", released)
	_check(player.get_video_texture() == null and player.get_stream_length() == 0.0,
		"cleared player returns its defaults")
	player.free()
	await _exercise_scheduled(stream_script, playback_script)
	if OS.get_cmdline_user_args().has("--require-rendering-device"):
		if RenderingServer.get_rendering_device() == null:
			_check(false, "GPU acceptance requires a RenderingDevice")
		else:
			await _exercise_rendered_frames(stream_script, playback_script)


func _exercise_rendered_frames(stream_script: Script, playback_script: Script) -> void:
	var image := Image.create(8, 8, false, Image.FORMAT_RGBA8)
	image.fill(Color.RED)
	image.fill_rect(Rect2i(4, 0, 4, 8), Color.GREEN)
	var texture := ImageTexture.create_from_image(image)
	var playback := VideoStreamPlayback.new()
	playback.set_script(playback_script)
	playback.call(&"kotlin_set_texture", texture.get_instance_id())
	var stream := VideoStream.new()
	stream.set_script(stream_script)
	stream.call(&"kotlin_set_playback", playback.get_instance_id())

	var viewport := SubViewport.new()
	viewport.size = image.get_size()
	viewport.transparent_bg = true
	viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	add_child(viewport)
	var player := VideoStreamPlayer.new()
	player.expand = true
	player.size = Vector2(viewport.size)
	player.stream = stream
	viewport.add_child(player)
	for frame in 2:
		if frame == 1:
			image.fill(Color.BLUE)
			image.fill_rect(Rect2i(4, 0, 4, 8), Color.WHITE)
			texture.update(image)
		await get_tree().process_frame
		RenderingServer.force_draw(false)
		var pixels := viewport.get_texture().get_image()
		var matches := pixels != null and pixels.get_size() == image.get_size()
		var samples := PackedStringArray()
		if matches:
			for x in [1, 6]:
				var sample := pixels.get_pixel(x, 4)
				samples.append(sample.to_html())
				matches = matches and sample.is_equal_approx(image.get_pixel(x, 4))
		_check(matches, "rendered video pixels in frame %d" % frame)
		print("VIDEO_GPU_READBACK frame=", frame, " matches=", matches, " rgba=", ",".join(samples))
	player.stream = null
	await get_tree().process_frame
	RenderingServer.force_draw(false)
	var cleared := viewport.get_texture().get_image()
	var blank := (cleared != null and cleared.get_size() == image.get_size() and player.get_video_texture() == null
		and cleared.get_pixel(1, 4).a == 0.0 and cleared.get_pixel(6, 4).a == 0.0)
	_check(blank, "clearing the video stream clears both rendered samples")
	print("VIDEO_GPU_CLEAR blank=", blank)
	viewport.free()


func _exercise_update(player: VideoStreamPlayer, playback: VideoStreamPlayback) -> void:
	# A detached player can dispatch the engine's internal-process notification synchronously.
	# Entering the tree registers an audio callback, even when the fixture reports zero channels.
	var finished := [0]
	player.finished.connect(func(): finished[0] += 1)
	playback.call(&"kotlin_arm_updates", 2)
	player.notification(Node.NOTIFICATION_INTERNAL_PROCESS)
	_check(player.is_playing() and finished[0] == 0, "first update leaves video playing")
	player.notification(Node.NOTIFICATION_INTERNAL_PROCESS)
	_check(not player.is_playing() and finished[0] == 1, "last update emits finished")
	player.notification(Node.NOTIFICATION_INTERNAL_PROCESS)
	_check(finished[0] == 1, "finished playback is not ticked")
	player.paused = true
	playback.call(&"kotlin_arm_updates", 1)
	player.notification(Node.NOTIFICATION_INTERNAL_PROCESS)
	var state := str(playback.call(&"kotlin_update_state"))
	_check(player.is_playing() and state == "updates=2 zero_delta=true" and finished[0] == 1,
		"paused playback is not ticked and detached deltas are zero")
	print("VIDEO_STREAM_VIRTUALS_UPDATES ", state, " finished=", finished[0])


func _exercise_scheduled(stream_script: Script, playback_script: Script) -> void:
	var stream := VideoStream.new()
	var playback := VideoStreamPlayback.new()
	stream.set_script(stream_script)
	playback.set_script(playback_script)
	if not playback.has_method(&"kotlin_prepare_scheduled"):
		_check(false, "scheduled playback script did not attach")
		return
	playback.call(&"kotlin_prepare_scheduled", 3)
	stream.call(&"kotlin_set_playback", playback.get_instance_id())

	var player := VideoStreamPlayer.new()
	player.stream = stream
	var finished := [0]
	player.finished.connect(func(): finished[0] += 1)
	add_child(player)
	player.play()
	_check(player.is_playing(), "playing state follows engine play")
	for _frame in range(20):
		await get_tree().process_frame
		if playback.call(&"kotlin_scheduled_updates") > 0:
			break
	_check(playback.call(&"kotlin_scheduled_updates") == 1, "first scheduled frame arrived")
	player.paused = true
	for _frame in range(3):
		await get_tree().process_frame
	_check(playback.call(&"kotlin_scheduled_updates") == 1 and finished[0] == 0,
		"paused scheduled playback did not tick or finish")
	player.paused = false
	for _frame in range(20):
		await get_tree().process_frame
		if finished[0] > 0:
			break
	for _frame in range(3):
		await get_tree().process_frame
	var state := str(playback.call(&"kotlin_scheduled_state"))
	_check(state == "plays=1 updates=3 first_zero=true later_positive=true"
		and finished[0] == 1 and not player.is_playing(), "scheduled resume, timing and single finished callback: %s" % state)
	print("VIDEO_STREAM_VIRTUALS_SCHEDULED ", state, " finished=", finished[0])
	player.stop()
	player.stream = null
	remove_child(player)
	player.free()


func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("VIDEO_STREAM_VIRTUALS_FAIL ", detail)
