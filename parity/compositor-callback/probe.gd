extends SceneTree

const FIXTURE := "res://scripts/kotlin_compositor_callback.kt"


func _initialize() -> void:
	_run.call_deferred()


func _settle(gpu: bool) -> void:
	for frame in range(4):
		if gpu:
			await RenderingServer.frame_post_draw
		await process_frame


func _sample(step: String, center_color: Color, corner_color: Color) -> bool:
	await _settle(true)
	var image := root.get_texture().get_image()
	if not _frame_fits(image):
		return false
	var center := image.get_pixel(image.get_width() >> 1, image.get_height() >> 1).to_html()
	var corner := image.get_pixel(10, 10).to_html()
	var matched := center == center_color.to_html() and corner == corner_color.to_html()
	var hash := HashingContext.new()
	hash.start(HashingContext.HASH_SHA256)
	hash.update(image.get_data())
	var saved := image.save_png(OS.get_environment("GODOT_KOTLIN_SHOT_DIR").path_join(step + ".png")) == OK
	print("COMPOSITOR_GPU step=", step, " center=", center, " corner=", corner,
		" matches=", matched, " sha256=", hash.finish().hex_encode())
	return matched and saved


func _run() -> void:
	var script := load(FIXTURE) as Script
	var effect := script.new() as CompositorEffect if script and script.can_instantiate() else null
	if not effect:
		quit(1)
		return
	effect.call("configure")
	var main_thread := OS.get_thread_caller_id()
	var gpu := RenderingServer.get_rendering_device() != null
	var required := "--require-rendering-device" in OS.get_cmdline_user_args()
	var separate := "--separate" in OS.get_cmdline_user_args()
	var compositor := Compositor.new()
	compositor.compositor_effects = [effect]
	var camera := Camera3D.new()
	camera.position.z = 3.0
	root.add_child(camera)
	var geometry := MeshInstance3D.new()
	geometry.mesh = BoxMesh.new()
	var material := StandardMaterial3D.new()
	material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	material.albedo_color = Color.GREEN
	geometry.material_override = material
	root.add_child(geometry)
	var world := WorldEnvironment.new()
	var environment := Environment.new()
	environment.background_mode = Environment.BG_COLOR
	environment.background_color = Color.BLUE
	world.environment = environment
	root.add_child(world)
	var configured := effect.effect_callback_type == CompositorEffect.EFFECT_CALLBACK_TYPE_POST_TRANSPARENT \
		and effect.access_resolved_color and compositor.compositor_effects == [effect]
	var skipped := true
	var thread_ok := true
	var frames := true
	if gpu:
		frames = await _sample("clean", Color.GREEN, Color.BLUE) and frames
		skipped = effect.call("draw_count") == 0
	world.compositor = compositor
	if gpu:
		frames = await _sample("active", Color.RED, Color.RED) and frames
		skipped = skipped and effect.call("draw_count") > 0
		thread_ok = effect.call("render_thread") != 0 \
			and ((effect.call("render_thread") != main_thread) == separate)
		root.msaa_3d = Viewport.MSAA_2X
		frames = await _sample("resolved", Color.RED, Color.RED) and frames
		root.msaa_3d = Viewport.MSAA_DISABLED
	effect.enabled = false
	if gpu:
		frames = await _sample("disabled", Color.GREEN, Color.BLUE) and frames
		var draws: int = effect.call("draw_count")
		await _settle(true)
		skipped = skipped and effect.call("draw_count") == draws
	effect.enabled = true
	if gpu:
		var draws: int = effect.call("draw_count")
		frames = await _sample("enabled", Color.RED, Color.RED) and frames
		skipped = skipped and effect.call("draw_count") > draws
	world.compositor = null
	if gpu:
		frames = await _sample("detached", Color.GREEN, Color.BLUE) and frames
	var final_draws: int = effect.call("draw_count")
	await _settle(gpu)
	skipped = skipped and effect.call("draw_count") == final_draws and (gpu or final_draws == 0)
	var no_failures := int(effect.call("failure_count")) == 0
	var token: WeakRef = weakref(effect)
	compositor.compositor_effects = []
	effect = null
	world.free()
	geometry.free()
	camera.free()
	if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
		var collector := Node.new()
		collector.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		collector.call("CollectWrappers")
		collector.free()
	await _settle(gpu)
	var released := token.get_ref() == null
	var passed := (gpu or not required) and configured and skipped and thread_ok and no_failures and released and frames
	print("COMPOSITOR_SHARED configured=", configured, " skipped=", skipped, " thread_ok=", thread_ok,
		" callback_ok=", no_failures, " released=", released)
	print("COMPOSITOR_RESULT passed=", passed)
	quit(0 if passed else 1)


static func _frame_fits(image: Image) -> bool:
	return image != null and not image.is_empty() and image.get_width() > 10 and image.get_height() > 10
