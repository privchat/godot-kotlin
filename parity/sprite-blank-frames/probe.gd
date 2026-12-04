extends SceneTree

class LocalRelay:
	extends Node

	func add_blank(frames: SpriteFrames, clip: StringName) -> void:
		frames.add_frame(clip, null, 2.0, 1)

	func clear_frame(frames: SpriteFrames, clip: StringName) -> void:
		frames.set_frame(clip, 2, null, 3.0)

const CLIP := &"blank-frames"
const EXPECTED_TRACE: Array[String] = ["0:texture", "1:blank", "2:blank", "3:texture"]

func _initialize() -> void:
	call_deferred("_run")

func _texture(extents: Vector2) -> PlaceholderTexture2D:
	var texture := PlaceholderTexture2D.new()
	texture.size = extents
	return texture

func _trace_frame(sprite: AnimatedSprite2D, trace: Array[String]) -> void:
	var surface := "blank" if sprite.sprite_frames.get_frame_texture(CLIP, sprite.frame) == null else "texture"
	trace.append("%d:%s" % [sprite.frame, surface])

func _play_through(frames: SpriteFrames) -> bool:
	var sprite := AnimatedSprite2D.new()
	sprite.sprite_frames = frames
	sprite.animation = CLIP
	root.add_child(sprite)
	var trace: Array[String] = []
	var finished := [0]
	var ticks := PackedInt32Array([0, 0, 0, 0])
	_trace_frame(sprite, trace)
	sprite.frame_changed.connect(func() -> void: _trace_frame(sprite, trace))
	sprite.animation_finished.connect(func() -> void: finished[0] += 1)
	sprite.play()
	for _tick in range(180):
		await process_frame
		if not sprite.is_playing():
			break
		ticks[sprite.frame] += 1
	var elapsed := ticks[2] >= ticks[1] + 3 and ticks[1] >= ticks[0] + 3 and ticks[1] >= ticks[3] + 3
	var played: bool = finished[0] == 1 and trace == EXPECTED_TRACE and sprite.frame == 3 and not sprite.is_playing() and elapsed
	print("SPRITE_BLANK_FRAMES_PLAY trace=", trace, " ticks=", ticks, " finished=", finished[0])
	sprite.free()
	return played

func _run() -> void:
	var relay: Node
	if "--stock" in OS.get_cmdline_user_args():
		relay = LocalRelay.new()
	else:
		var script := load("res://scripts/kotlin_sprite_blank_frames.kt")
		if script == null or not script.can_instantiate():
			quit(1)
			return
		relay = script.new()
	root.add_child(relay)
	var first := _texture(Vector2(4, 5))
	var retired := _texture(Vector2(8, 9))
	var last := _texture(Vector2(13, 15))
	var retired_id := retired.get_instance_id()
	var frames := SpriteFrames.new()
	frames.add_animation(CLIP)
	frames.set_animation_loop(CLIP, false)
	frames.set_animation_speed(CLIP, 30.0)
	frames.add_frame(CLIP, first)
	frames.add_frame(CLIP, retired)
	frames.add_frame(CLIP, last)
	var changes := [0]
	frames.changed.connect(func() -> void: changes[0] += 1)
	relay.call("add_blank", frames, CLIP)
	var inserted := frames.get_frame_count(CLIP) == 4 and frames.get_frame_texture(CLIP, 1) == null \
		and frames.get_frame_texture(CLIP, 2) == retired
	var live := AnimatedSprite2D.new()
	live.sprite_frames = frames
	live.animation = CLIP
	root.add_child(live)
	live.play()
	live.set_frame_and_progress(2, 0.375)
	var property_changes := [0]
	var frame_changes := [0]
	live.property_list_changed.connect(func() -> void: property_changes[0] += 1)
	live.frame_changed.connect(func() -> void: frame_changes[0] += 1)
	var bounds := true
	if relay.has_method("reject_overwide"):
		var refused: bool = relay.call("reject_overwide", frames, CLIP)
		var intact: bool = frames.get_frame_count(CLIP) == 4 and frames.get_frame_texture(CLIP, 2) == retired and changes[0] == 1 \
			and live.is_playing() and live.frame == 2 and live.frame_progress == 0.375 \
			and property_changes[0] == 0 and frame_changes[0] == 0
		bounds = refused and intact
		print("SPRITE_BLANK_FRAMES_NATIVE refused=", refused, " intact=", intact)
	relay.call("clear_frame", frames, CLIP)
	var cleared := frames.get_frame_count(CLIP) == 4 and frames.get_frame_texture(CLIP, 2) == null
	var synchronized: bool = live.sprite_frames == frames and live.frame == 2 and live.frame_progress == 0.375 \
		and live.is_playing() and property_changes[0] == 1 and frame_changes[0] == 0
	live.free()
	var durations := frames.get_frame_duration(CLIP, 0) == 1.0 and frames.get_frame_duration(CLIP, 1) == 2.0 \
		and frames.get_frame_duration(CLIP, 2) == 3.0 and frames.get_frame_duration(CLIP, 3) == 1.0
	var preserved := frames.get_frame_texture(CLIP, 0) == first and frames.get_frame_texture(CLIP, 3) == last \
		and frames.get_animation_speed(CLIP) == 30.0 and not frames.get_animation_loop(CLIP)
	var signaled: bool = changes[0] == 2
	retired = null
	if relay.has_method("settle_managed_references"):
		relay.call("settle_managed_references")
	await process_frame
	var released := not is_instance_id_valid(retired_id)
	var played := await _play_through(frames)
	var saved := await _roundtrip(frames)
	var failures := 0 if inserted and cleared and durations and bounds and preserved and signaled and released and played and saved and synchronized else 1
	print("SPRITE_BLANK_FRAMES inserted=", inserted, " cleared=", cleared, " durations=", durations, " preserved=", preserved,
		" signaled=", signaled, " released=", released, " played=", played, " saved=", saved, " live=", synchronized)
	print("SPRITE_BLANK_FRAMES_RESULT failures=", failures)
	quit(failures)

func _roundtrip(frames: SpriteFrames) -> bool:
	for extension in ["tres", "res"]:
		var path := "user://sprite-blank-frames.%s" % extension
		if ResourceSaver.save(frames, path) != OK:
			return false
		var copy := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) as SpriteFrames
		DirAccess.remove_absolute(path)
		if copy == null or copy.get_frame_count(CLIP) != 4 or copy.get_frame_duration(CLIP, 1) != 2.0 \
				or copy.get_frame_duration(CLIP, 2) != 3.0 or not (await _play_through(copy)):
			return false
	return true
