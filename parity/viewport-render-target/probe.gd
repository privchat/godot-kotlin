extends SceneTree

const FIXTURE := "res://scripts/kotlin_viewport_render_target.kt"
const INITIAL := Vector2i(32, 24)
const LARGER := Vector2i(48, 36)


func _initialize() -> void:
	_run.call_deferred()


func _settle() -> void:
	for frame in range(4):
		await RenderingServer.frame_post_draw
		await process_frame


func _frame(fixture: Node, texture: ViewportTexture, step: String, size: Vector2i, color: Color, attached := true) -> bool:
	await _settle()
	var image := root.get_texture().get_image()
	if not image or image.is_empty():
		return false
	var readback := bool(fixture.call("readback", texture, size, color))
	var left := image.get_pixel(20, 20).to_html()
	var right := image.get_pixel(110, 20).to_html()
	var expected := color.to_html() if attached and color.a > 0 else Color.BLACK.to_html()
	var matched := readback and left == expected and right == expected
	var folder := OS.get_environment("GODOT_KOTLIN_SHOT_DIR")
	var saved := not folder.is_empty() and image.save_png(folder.path_join(step + ".png")) == OK
	var hash := HashingContext.new()
	hash.start(HashingContext.HASH_SHA256)
	hash.update(image.get_data())
	print("VIEWPORT_GPU step=", step, " target=", color.to_html(), " size=", size.x, "x", size.y,
		" left=", left, " right=", right, " matches=", matched, " sha256=", hash.finish().hex_encode())
	return matched and saved


func _run() -> void:
	var fixture_script := load(FIXTURE) as Script
	if not fixture_script or not fixture_script.can_instantiate():
		quit(1)
		return
	var fixture := fixture_script.new() as Node
	root.add_child(fixture)
	var viewport := SubViewport.new()
	fixture.call("configure", viewport, INITIAL)
	root.add_child(viewport)
	var tile := ColorRect.new()
	tile.size = Vector2(64, 64)
	viewport.add_child(tile)
	var sprite := Sprite2D.new()
	sprite.centered = false
	sprite.position = Vector2(10, 10)
	root.add_child(sprite)
	var hud := TextureRect.new()
	hud.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	hud.position = Vector2(100, 10)
	hud.size = Vector2(64, 48)
	root.add_child(hud)
	var config := viewport.size == INITIAL and viewport.transparent_bg and \
		viewport.render_target_update_mode == SubViewport.UPDATE_DISABLED
	var texture := fixture.call("bind_target", viewport, sprite, hud) as ViewportTexture
	var bound := texture and sprite.texture == texture and hud.texture == texture
	var stable := false
	var frames := true
	if bound:
		var rid := texture.get_rid()
		fixture.call("paint", tile, Color.RED, true)
		fixture.call("schedule", viewport, SubViewport.CLEAR_MODE_ALWAYS)
		config = config and viewport.render_target_update_mode == SubViewport.UPDATE_ONCE
		var gpu := DisplayServer.get_name() != "headless"
		if gpu:
			RenderingServer.set_default_clear_color(Color.BLACK)
			frames = await _frame(fixture, texture, "red", INITIAL, Color.RED) and frames
			fixture.call("paint", tile, Color.GREEN, true)
			frames = await _frame(fixture, texture, "frozen", INITIAL, Color.RED) and frames
			fixture.call("schedule", viewport, SubViewport.CLEAR_MODE_ALWAYS)
			frames = await _frame(fixture, texture, "green", INITIAL, Color.GREEN) and frames
		fixture.call("configure", viewport, LARGER)
		config = config and viewport.size == LARGER and viewport.render_target_update_mode == SubViewport.UPDATE_DISABLED
		fixture.call("paint", tile, Color.BLUE, true)
		fixture.call("schedule", viewport, SubViewport.CLEAR_MODE_ALWAYS)
		if gpu:
			frames = await _frame(fixture, texture, "resized", LARGER, Color.BLUE) and frames
		fixture.call("paint", tile, Color.BLUE, false)
		fixture.call("schedule", viewport, SubViewport.CLEAR_MODE_NEVER)
		config = config and viewport.render_target_clear_mode == SubViewport.CLEAR_MODE_NEVER
		if gpu:
			frames = await _frame(fixture, texture, "retained", LARGER, Color.BLUE) and frames
		fixture.call("schedule", viewport, SubViewport.CLEAR_MODE_ONCE)
		config = config and viewport.render_target_clear_mode == SubViewport.CLEAR_MODE_ONCE
		if gpu:
			frames = await _frame(fixture, texture, "cleared", LARGER, Color(0, 0, 0, 0)) and frames
		fixture.call("paint", tile, Color.YELLOW, true)
		fixture.call("schedule", viewport, SubViewport.CLEAR_MODE_ALWAYS)
		if gpu:
			frames = await _frame(fixture, texture, "recovered", LARGER, Color.YELLOW) and frames
		stable = viewport.get_texture() == texture and sprite.texture == texture and hud.texture == texture and \
			(not gpu or (rid.is_valid() and texture.get_rid() == rid))
		fixture.call("unbind_target", sprite, hud)
		if gpu:
			frames = await _frame(fixture, texture, "detached", LARGER, Color.YELLOW, false) and frames
	var detached := sprite.texture == null and hud.texture == null
	var ids := [viewport.get_instance_id(), tile.get_instance_id(), sprite.get_instance_id(),
		hud.get_instance_id(), fixture.get_instance_id()]
	hud.free()
	sprite.free()
	texture = null
	viewport.free()
	fixture.free()
	await process_frame
	var released := ids.all(func(id: int): return not is_instance_id_valid(id))
	print("VIEWPORT_SHARED config=", config, " bound=", bool(bound), " stable=", stable,
		" detached=", detached, " released=", released)
	var passed := config and bool(bound) and stable and detached and released and frames
	print("VIEWPORT_RESULT passed=", passed)
	quit(0 if passed else 1)
