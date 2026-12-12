extends SceneTree

const FIXTURE := "res://scripts/kotlin_sprite_blank_frames.kt"
const CLIP := &"blank-frames"
const BLANK := Color(0, 0, 0, 0)

func _initialize() -> void:
	verify.call_deferred()

func paint(color: Color) -> ImageTexture:
	var image := Image.create_empty(16, 8, false, Image.FORMAT_RGBA8)
	image.fill(color)
	return ImageTexture.create_from_image(image)

func frame(viewport: SubViewport, stage: String, color: Color) -> bool:
	if viewport == null:
		return true
	for tick in 2:
		await process_frame
	RenderingServer.force_draw(false)
	var image := viewport.get_texture().get_image()
	if image == null or image.get_size() != viewport.size:
		return false
	image.convert(Image.FORMAT_RGBA8)
	var matches := true
	for y in image.get_height():
		for x in image.get_width():
			var expected := color if x >= 4 and x < 20 and y >= 4 and y < 12 else BLANK
			matches = image.get_pixel(x, y) == expected and matches
	var directory := OS.get_environment("GODOT_KOTLIN_SHOT_DIR")
	var digest := HashingContext.new()
	digest.start(HashingContext.HASH_SHA256)
	digest.update(image.get_data())
	print("ANIMATION_BLANK_GPU step=", stage, " center=", image.get_pixel(12, 8).to_html(),
		" matches=", matches, " sha256=", digest.finish().hex_encode())
	return matches and not directory.is_empty() and image.save_png(directory.path_join(stage + ".png")) == OK

func settle(relay: Node) -> void:
	if relay.has_method("settle_managed_references"):
		relay.call("settle_managed_references")
	await process_frame

func sprite_run(relay: Node, viewport: SubViewport, parent: Node) -> bool:
	var frames := SpriteFrames.new()
	frames.add_animation(CLIP)
	frames.set_animation_loop(CLIP, false)
	frames.set_animation_speed(CLIP, 6.0)
	var retired := paint(Color.BLUE)
	var retired_id := retired.get_instance_id()
	frames.add_frame(CLIP, paint(Color.RED))
	frames.add_frame(CLIP, retired)
	frames.add_frame(CLIP, paint(Color.LIME))
	relay.call("add_blank", frames, CLIP)
	var inserted := frames.get_frame_count(CLIP) == 4 and frames.get_frame_texture(CLIP, 1) == null
	var sprite := AnimatedSprite2D.new()
	sprite.sprite_frames = frames
	sprite.position = Vector2(4, 4)
	sprite.centered = false
	sprite.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	parent.add_child(sprite)
	sprite.play(CLIP)
	sprite.speed_scale = 0
	sprite.set_frame_and_progress(2, 0.375)
	var before := await frame(viewport, "sprite_live_before", Color.BLUE)
	relay.call("clear_frame", frames, CLIP)
	var stable := sprite.is_playing() and sprite.frame == 2 and sprite.frame_progress == 0.375
	var cleared := await frame(viewport, "sprite_live_cleared", BLANK)
	retired = null
	await settle(relay)
	var released := not is_instance_id_valid(retired_id)
	sprite.stop()
	sprite.speed_scale = 1
	sprite.play(CLIP)
	var steps := ["sprite_first", "sprite_inserted", "sprite_cleared", "sprite_recovered"]
	var colors := [Color.RED, BLANK, BLANK, Color.LIME]
	var seen: Array[int] = []
	var rendered := true
	for tick in 150:
		if seen.is_empty() or seen.back() != sprite.frame:
			var active := sprite.frame
			seen.append(active)
			var screenshot := await frame(viewport, steps[active], colors[active])
			rendered = rendered and screenshot and sprite.frame == active
		if not sprite.is_playing():
			break
		await process_frame
	var played := seen == [0, 1, 2, 3] and not sprite.is_playing()
	sprite.free()
	print("ANIMATION_BLANK_SPRITE inserted=", inserted, " live=", stable, " released=", released, " played=", played)
	return inserted and stable and released and played and before and cleared and rendered

func texture_run(relay: Node, viewport: SubViewport, parent: Node) -> bool:
	var animation := AnimatedTexture.new()
	animation.pause = true
	animation.frames = 2
	animation.current_frame = 1
	var old := paint(Color.BLUE)
	var old_id := old.get_instance_id()
	var display := TextureRect.new()
	display.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	display.position = Vector2(4, 4)
	display.size = Vector2(16, 8)
	display.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	display.texture = animation
	parent.add_child(display)
	var initially_blank := await frame(viewport, "texture_initial", BLANK)
	relay.call("set_animated_texture_frame", animation, 0, old)
	relay.call("set_animated_texture_frame", animation, 1, old)
	var before := await frame(viewport, "texture_before", Color.BLUE)
	relay.call("set_animated_texture_frame", animation, 1, null)
	var isolated := animation.current_frame == 1 and animation.get_frame_texture(1) == null \
		and animation.get_frame_texture(0) == old and animation.get_size() == Vector2.ONE
	var cleared := await frame(viewport, "texture_cleared", BLANK)
	animation.current_frame = 0
	var previous := await frame(viewport, "texture_neighbor", Color.BLUE)
	var replacement := paint(Color.LIME)
	var replacement_id := replacement.get_instance_id()
	relay.call("set_animated_texture_frame", animation, 1, replacement)
	animation.current_frame = 1
	var resumed := await frame(viewport, "texture_recovered", Color.LIME)
	var installed := animation.get_frame_texture(1) == replacement and animation.get_frame_texture(0) == old
	var animation_id := animation.get_instance_id()
	display.free()
	animation = null
	old = null
	replacement = null
	await settle(relay)
	var released := not is_instance_id_valid(animation_id) and not is_instance_id_valid(old_id) \
		and not is_instance_id_valid(replacement_id)
	print("ANIMATION_BLANK_TEXTURE isolated=", isolated, " installed=", installed, " released=", released)
	return isolated and installed and released and initially_blank and before and cleared and previous and resumed

func verify() -> void:
	var arguments := OS.get_cmdline_user_args()
	var rd := "--require-rendering-device" in arguments
	var gl := "--require-opengl" in arguments
	var gpu := rd or gl
	if (rd and RenderingServer.get_rendering_device() == null) or (gl and (
			DisplayServer.get_name() == "headless" or RenderingServer.get_current_rendering_driver_name() != "opengl3")):
		push_error("The requested graphics backend is unavailable")
		quit(1)
		return
	var relay := load(FIXTURE).new() as Node
	if relay == null:
		quit(1)
		return
	root.add_child(relay)
	var viewport: SubViewport
	if gpu:
		var container := SubViewportContainer.new()
		viewport = SubViewport.new()
		viewport.size = Vector2i(24, 16)
		viewport.transparent_bg = true
		viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
		root.add_child(container)
		container.add_child(viewport)
	var parent: Node = viewport if gpu else root
	var sprite := await sprite_run(relay, viewport, parent)
	var texture := await texture_run(relay, viewport, parent)
	if gpu:
		viewport.get_parent().free()
	relay.free()
	var failures := int(not sprite) + int(not texture)
	print("ANIMATION_BLANK_RESULT failures=", failures)
	quit(int(failures != 0))
