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
	var arguments := OS.get_cmdline_user_args()
	var rd := "--require-rendering-device" in arguments
	var gl := "--require-opengl" in arguments
	var gpu := rd or gl
	var unavailable := (rd and RenderingServer.get_rendering_device() == null) or (gl and (
			DisplayServer.get_name() == "headless" or RenderingServer.get_current_rendering_driver_name() != "opengl3"))
	if unavailable:
		_check(false, "requested GPU driver unavailable")
	elif not gpu and "--video-file" in arguments:
		await _exercise_file(stream_script, playback_script, false)
	elif gpu:
		await _exercise_rendered_frames(stream_script, playback_script)
		if "--video-timeline" in arguments:
			await _exercise_timeline(stream_script, playback_script)
			if "--video-file" in arguments:
				await _exercise_file(stream_script, playback_script)


func _verify_pixels(pixels: Image, expected: Image, step: String) -> bool:
	if pixels == null or pixels.get_size() != expected.get_size():
		return false
	pixels.convert(Image.FORMAT_RGBA8)
	var directory := OS.get_environment("GODOT_KOTLIN_SHOT_DIR")
	if not directory.is_empty():
		var digest := HashingContext.new()
		digest.start(HashingContext.HASH_SHA256)
		digest.update(pixels.get_data())
		print("VIDEO_GPU_FRAME step=", step, " matches=", pixels.get_data() == expected.get_data(),
			" sha256=", digest.finish().hex_encode())
		if pixels.save_png(directory.path_join(step + ".png")) != OK:
			return false
	return pixels.get_data() == expected.get_data()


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
		var matches := _verify_pixels(pixels, image, "frame%d" % frame)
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
	image.fill(Color(0, 0, 0, 0))
	var blank := _verify_pixels(cleared, image, "cleared") and player.get_video_texture() == null
	_check(blank, "clearing the video stream clears every pixel")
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


func _exercise_timeline(stream_script: Script, playback_script: Script) -> void:
	RenderingServer.call_on_render_thread(func():
		print("CANVAS_RENDER_MAIN=", OS.get_thread_caller_id() == OS.get_main_thread_id()))
	var image := Image.create(13, 7, false, Image.FORMAT_RGBA8)
	image.fill(Color.RED)
	var texture := ImageTexture.create_from_image(image)
	var playback := VideoStreamPlayback.new()
	playback.set_script(playback_script)
	playback.call("kotlin_set_texture", texture.get_instance_id())
	playback.call("kotlin_prepare_scheduled", 3)
	var stream := VideoStream.new()
	stream.set_script(stream_script)
	stream.call("kotlin_set_playback", playback.get_instance_id())
	var viewport := SubViewport.new()
	viewport.transparent_bg = true
	viewport.size = image.get_size()
	viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	add_child(viewport)
	var player := VideoStreamPlayer.new()
	player.expand = true
	player.size = Vector2(viewport.size)
	player.stream = stream
	viewport.add_child(player)
	var finished := [0]
	player.finished.connect(func(): finished[0] += 1)
	player.play()
	for _frame in 20:
		await get_tree().process_frame
		if playback.call("kotlin_scheduled_updates") > 0:
			break
	player.paused = true
	for phase in ["pause1", "pause2", "pause3", "resume", "finish", "hold", "empty"]:
		if phase == "resume":
			image.fill(Color.BLUE)
			image.fill_rect(Rect2i(6, 0, 7, 7), Color.GREEN)
			texture.update(image)
			player.paused = false
		elif phase == "empty":
			player.stream = null
			image.fill(Color(0, 0, 0, 0))
		await get_tree().process_frame
		RenderingServer.force_draw(false)
		var count := int(playback.call("kotlin_scheduled_updates"))
		var expected := 1 if phase.begins_with("pause") else (2 if phase == "resume" else 3)
		var matched := _verify_pixels(viewport.get_texture().get_image(), image, phase)
		var attached := player.get_video_texture() == (null if phase == "empty" else texture)
		_check(matched and attached and count == expected and finished[0] == int(expected == 3)
			and player.is_playing() == (expected < 3), "video timeline %s" % phase)
		print("VIDEO_TIMELINE ", phase, " updates=", count, " finished=", finished[0], " pixels=", matched, " attached=", attached)
	viewport.free()


func _present_clip(source: SubViewport) -> Viewport:
	var surface: Viewport = get_tree().root
	if DisplayServer.get_name() == "headless":
		var target := SubViewport.new()
		target.size = Vector2i(960, 540)
		target.render_target_update_mode = SubViewport.UPDATE_ALWAYS
		add_child(target)
		surface = target
	var layer := CanvasLayer.new()
	layer.name = "ClipPresentation"
	surface.add_child(layer)
	var background := ColorRect.new()
	background.size = Vector2(960, 540)
	background.color = Color.RED
	layer.add_child(background)
	var video := TextureRect.new()
	video.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	video.texture = source.get_texture()
	video.position = Vector2(320, 190)
	video.size = Vector2(320, 160)
	layer.add_child(video)
	var overlay := ColorRect.new()
	overlay.position = Vector2(400, 330)
	overlay.size = Vector2(160, 40)
	overlay.color = Color.GREEN
	layer.add_child(overlay)
	return surface


func _capture_presentation(surface: Viewport, step: String) -> void:
	if surface == get_tree().root:
		await RenderingServer.frame_post_draw
	else:
		RenderingServer.force_draw(false)
	var frame := surface.get_texture().get_image()
	var path := OS.get_environment("GODOT_KOTLIN_SHOT_DIR").path_join(step + ".png")
	_check(frame != null and frame.save_png(path) == OK, "save presentation " + step)
	print("VIDEO_PRESENT step=", step, " root=", surface == get_tree().root)


func _exercise_file(stream_script: Script, playback_script: Script, rendered := true) -> void:
	var clip := load("res://phases.ogv") as VideoStreamTheora
	if not clip:
		_check(false, "load packed Theora stream")
		return
	var decoder := VideoStreamPlayer.new()
	decoder.visible = false
	decoder.stream = clip
	add_child(decoder)
	var done := [0]
	decoder.finished.connect(func(): done[0] += 1)
	decoder.play()
	var texture := decoder.get_video_texture()
	if not texture or texture.get_size() != Vector2(32, 16):
		_check(false, "decoded texture size")
		decoder.free()
		return
	var playback := VideoStreamPlayback.new()
	playback.set_script(playback_script)
	playback.call(&"kotlin_set_texture", texture.get_instance_id())
	var stream := VideoStream.new()
	stream.set_script(stream_script)
	stream.call(&"kotlin_set_playback", playback.get_instance_id())
	var viewport := SubViewport.new()
	viewport.transparent_bg = true
	viewport.size = Vector2i(32, 16)
	viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	add_child(viewport)
	var display := VideoStreamPlayer.new()
	display.expand = true
	display.size = Vector2(viewport.size)
	display.stream = stream
	viewport.add_child(display)
	var surface := _present_clip(viewport) if rendered else null
	var updates := [0]
	texture.changed.connect(func(): updates[0] += 1)
	var last_updates := 0
	var next := 0
	for _tick in 300:
		await get_tree().process_frame
		var pos := decoder.stream_position
		if next < 3 and pos >= next + 0.35:
			_check(pos < next + 0.8 and display.get_video_texture() == texture, "decoded frame timing and identity")
			decoder.paused = true
			_check(updates[0] > last_updates, "decoder updated the shared texture")
			last_updates = updates[0]
			var pixels: Image
			if rendered:
				await _capture_presentation(surface, "present%d" % next)
				pixels = viewport.get_texture().get_image()
				var path := OS.get_environment("GODOT_KOTLIN_SHOT_DIR").path_join("clip%d.png" % next)
				_check(pixels.save_png(path) == OK, "save decoded frame")
			print("VIDEO_TEXTURE phase=", next, " updates=", last_updates)
			for held in 3:
				await get_tree().process_frame
				if rendered:
					await _capture_presentation(surface, "present%d_hold%d" % [next, held])
					_check(viewport.get_texture().get_image().get_data() == pixels.get_data(), "pause holds pixels")
				_check(decoder.stream_position == pos and updates[0] == last_updates, "pause holds decoded frame")
			print("VIDEO_FILE phase=", next, " position=", pos, " held=3")
			decoder.paused = false
			next += 1
		if done[0] > 0:
			break
	_check(next == 3 and done[0] == 1 and not decoder.is_playing(), "decoded clip finished once")
	display.stream = null
	decoder.stream = null
	await get_tree().process_frame
	if rendered:
		await _capture_presentation(surface, "present_clear")
		var empty := viewport.get_texture().get_image()
		empty.convert(Image.FORMAT_RGBA8)
		var zeros := PackedByteArray()
		zeros.resize(32 * 16 * 4)
		_check(empty.get_data() == zeros, "decoded viewport cleared")
		surface.get_node("ClipPresentation").free()
		if surface != get_tree().root:
			surface.free()
	_check(display.get_video_texture() == null and decoder.get_video_texture() == null,
		"decoded stream cleared")
	print("VIDEO_FILE finished=", done[0], " phases=", next)
	viewport.free()
	decoder.free()
