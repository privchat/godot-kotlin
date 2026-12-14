extends SceneTree

const FIXTURE := "res://scripts/kotlin_shader_default_texture_render.kt"
const SAMPLER := &"layers"
const SOURCE := """
shader_type canvas_item;
render_mode unshaded, blend_disabled;
uniform sampler2D layers[2] : filter_nearest, repeat_disable;
void fragment() {
	COLOR = UV.x < 0.5 ? texture(layers[0], UV) : texture(layers[1], UV);
}
"""

func _initialize() -> void:
	verify.call_deferred()

func make_texture(color: Color) -> ImageTexture:
	var image := Image.create_empty(2, 2, false, Image.FORMAT_RGBA8)
	image.fill(color)
	return ImageTexture.create_from_image(image)

func slot(shader: Shader, index: int) -> int:
	var texture := shader.get_default_texture_parameter(SAMPLER, index)
	return 0 if texture == null else texture.get_instance_id()

func verify_frame(viewport: SubViewport, stage: String, left: Color, right: Color) -> bool:
	if viewport == null:
		return true
	for frame in 3:
		await process_frame
	RenderingServer.force_draw(false)
	var image := viewport.get_texture().get_image()
	if image == null or image.get_size() != viewport.size:
		return false
	image.convert(Image.FORMAT_RGBA8)
	var matches := true
	for y in image.get_height():
		for x in image.get_width():
			var expected := left if x < image.get_width() / 2 else right
			matches = matches and image.get_pixel(x, y) == expected
	var directory := OS.get_environment("GODOT_KOTLIN_SHOT_DIR")
	var saved := not directory.is_empty() and image.save_png(directory.path_join(stage + ".png")) == OK
	var digest := HashingContext.new()
	digest.start(HashingContext.HASH_SHA256)
	digest.update(image.get_data())
	print("SHADER_DEFAULT_GPU step=", stage, " left=", image.get_pixel(0, 0).to_html(),
		" right=", image.get_pixel(image.get_width() - 1, 0).to_html(),
		" matches=", matches, " sha256=", digest.finish().hex_encode())
	return matches and saved

func verify() -> void:
	var arguments := OS.get_cmdline_user_args()
	var rd := "--require-rendering-device" in arguments
	var gl := "--require-opengl" in arguments
	var gpu := rd or gl
	var unavailable := (rd and RenderingServer.get_rendering_device() == null) or (gl and (
			DisplayServer.get_name() == "headless" or RenderingServer.get_current_rendering_driver_name() != "opengl3"))
	if unavailable:
		quit(1)
		return
	var adapter := load(FIXTURE).new() as Node
	if adapter == null:
		push_error("Shader texture adapter could not be created")
		quit(1)
		return
	root.add_child(adapter)
	var shader := Shader.new()
	shader.code = SOURCE
	var shader_id := shader.get_instance_id()
	var viewport: SubViewport
	var material: ShaderMaterial
	var material_id := 0
	var display: ColorRect
	if gpu:
		var container := SubViewportContainer.new()
		viewport = SubViewport.new()
		viewport.size = Vector2i(64, 32)
		viewport.transparent_bg = true
		viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
		root.add_child(container)
		container.add_child(viewport)
		material = ShaderMaterial.new()
		material_id = material.get_instance_id()
		material.shader = shader
		display = ColorRect.new()
		display.size = Vector2(viewport.size)
		display.material = material
		viewport.add_child(display)
	var failures := int(not await verify_frame(viewport, "initial", Color.WHITE, Color.WHITE))
	var initial := slot(shader, 0) == 0 and slot(shader, 1) == 0
	var first := make_texture(Color.RED)
	var second := make_texture(Color.LIME)
	var first_id := first.get_instance_id()
	var second_id := second.get_instance_id()
	adapter.call("set_default", shader, 0, first)
	adapter.call("set_default", shader, 1, second)
	first = null
	second = null
	failures += int(not await verify_frame(viewport, "assigned", Color.RED, Color.LIME))
	var assigned := slot(shader, 0) == first_id and slot(shader, 1) == second_id
	adapter.call("set_default", shader, 0, null)
	adapter.call("set_default", shader, 0, null)
	failures += int(not await verify_frame(viewport, "cleared_first", Color.WHITE, Color.LIME))
	var isolated := slot(shader, 0) == 0 and slot(shader, 1) == second_id and not is_instance_id_valid(first_id)
	var replacement := make_texture(Color.BLUE)
	var replacement_id := replacement.get_instance_id()
	adapter.call("set_default", shader, 0, replacement)
	replacement = null
	failures += int(not await verify_frame(viewport, "rebound", Color.BLUE, Color.LIME))
	var rebound := slot(shader, 0) == replacement_id and slot(shader, 1) == second_id
	adapter.call("set_default", shader, 1, null)
	failures += int(not await verify_frame(viewport, "cleared_second", Color.BLUE, Color.WHITE))
	var reverse := slot(shader, 0) == replacement_id and slot(shader, 1) == 0 and not is_instance_id_valid(second_id)
	if gpu:
		display.visible = false
		display.material = null
		material = null
	shader = null
	var blank := Color(0, 0, 0, 0)
	failures += int(not await verify_frame(viewport, "released", blank, blank))
	if gpu:
		viewport.get_parent().free()
	var released := not is_instance_id_valid(replacement_id) and not is_instance_id_valid(shader_id) and \
		(material_id == 0 or not is_instance_id_valid(material_id))
	adapter.free()
	failures += int(not (initial and assigned and isolated and rebound and reverse and released))
	print("SHADER_DEFAULT_SHARED initial=", initial, " assigned=", assigned, " isolated=", isolated,
		" rebound=", rebound, " reverse=", reverse, " released=", released)
	print("SHADER_DEFAULT_RESULT failures=", failures)
	quit(int(failures != 0))
