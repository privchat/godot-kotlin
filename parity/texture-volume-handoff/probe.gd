extends SceneTree

const FIXTURE := "res://scripts/kotlin_volume_slice_handoff.kt"
const VOLUME_SHADER := """
shader_type canvas_item;
render_mode unshaded;
uniform sampler3D volume : filter_nearest, repeat_disable;
uniform bool has_volume = false;
void fragment() {
	float layer = UV.x < 0.5 ? 0.25 : 0.75;
	COLOR = has_volume ? texture(volume, vec3(0.5, 0.5, layer)) : vec4(0.0);
}
"""

func _initialize() -> void:
	verify.call_deferred()

func export_slices(images: Array[Image], round_: int) -> bool:
	if images.size() != 2:
		return false
	for index in images.size():
		var image := images[index]
		var color := Color.RED if index == 0 else Color.LIME
		if image.get_size() != Vector2i(4, 2) or image.get_format() != Image.FORMAT_RGBA8 or image.get_pixel(0, 0) != color:
			return false
		var file := "res://volume_%d_%d.png" % [round_, index]
		if image.save_png(file) != OK:
			return false
		var loaded := Image.load_from_file(file)
		if loaded == null or loaded.get_size() != image.get_size() or loaded.get_pixel(0, 0) != color:
			return false
	return true

func mount_volume(material: ShaderMaterial) -> SubViewport:
	var container := SubViewportContainer.new()
	var viewport := SubViewport.new()
	viewport.size = Vector2i(64, 32)
	viewport.transparent_bg = true
	viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(container)
	container.add_child(viewport)

	var shader := Shader.new()
	shader.code = VOLUME_SHADER
	material.shader = shader
	var display := ColorRect.new()
	display.size = Vector2(viewport.size)
	display.material = material
	viewport.add_child(display)
	return viewport

func upload_slices(material: ShaderMaterial, slices: Array[Image]) -> int:
	var uploaded := ImageTexture3D.new()
	if uploaded.create(Image.FORMAT_RGBA8, 4, 2, 2, false, slices) != OK:
		return 0
	material.set_shader_parameter(&"volume", uploaded)
	material.set_shader_parameter(&"has_volume", true)
	return uploaded.get_instance_id()

func verify_volume_frame(viewport: SubViewport, stage: String, left: Color, right: Color) -> bool:
	for _frame in range(3):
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
			if image.get_pixel(x, y) != expected:
				matches = false
	var directory := OS.get_environment("GODOT_KOTLIN_SHOT_DIR")
	var saved := not directory.is_empty() and image.save_png(directory.path_join(stage + ".png")) == OK
	var digest := HashingContext.new()
	digest.start(HashingContext.HASH_SHA256)
	digest.update(image.get_data())
	print("TEXTURE_VOLUME_GPU step=", stage,
		" left=", image.get_pixel(0, 0).to_html(), " right=", image.get_pixel(image.get_width() - 1, 0).to_html(),
		" matches=", matches, " sha256=", digest.finish().hex_encode())
	return matches and saved

func verify() -> void:
	var texture := load(FIXTURE).new() as Texture3D
	if texture == null:
		quit(1)
		return
	var texture_id := texture.get_instance_id()
	var failures := 0
	var arguments := OS.get_cmdline_user_args()
	var rd := "--require-rendering-device" in arguments
	var gl := "--require-opengl" in arguments
	var gpu := rd or gl
	var unavailable := (rd and RenderingServer.get_rendering_device() == null) or (gl and (
			DisplayServer.get_name() == "headless" or RenderingServer.get_current_rendering_driver_name() != "opengl3"))
	if unavailable:
		print("TEXTURE_VOLUME_GPU_MISSING requested driver")
		quit(1)
		return
	var viewport: SubViewport
	var material: ShaderMaterial
	var uploaded_id := 0
	if gpu:
		material = ShaderMaterial.new()
		viewport = mount_volume(material)
	for round_ in 3:
		var declined := round_ == 1
		texture.call("configure_slices", int(declined))
		var slices := texture.get_data()
		var ids: Variant = texture.call("slice_ids")
		if texture.has_method("release_authored_slices"):
			texture.call("release_authored_slices")
		var typed := slices.is_typed() and slices.get_typed_builtin() == TYPE_OBJECT and slices.get_typed_class_name() == &"Image"
		var expected_size := 0 if declined else 2
		var artifact := slices.is_empty() if declined else export_slices(slices, round_)
		var valid_ids: bool = ids.size() == 2 and ids[0] != ids[1]
		var independently_live := valid_ids
		if not declined:
			for id: int in ids:
				independently_live = independently_live and is_instance_id_valid(id)
		var previous_upload := uploaded_id
		if gpu and not declined:
			if round_ == 2:
				slices.reverse()
			uploaded_id = upload_slices(material, slices)
		slices.clear()
		# ImageTexture3D.create can enqueue a Vector<Ref<Image>> on the render
		# thread. The caller is done now, but the upload can still own slices.
		var pending := 0
		if gpu and not declined:
			for id: int in ids:
				pending += int(is_instance_id_valid(id))
			RenderingServer.force_sync()
		var released := valid_ids
		for id: int in ids:
			released = released and not is_instance_id_valid(id)
		if gpu and not declined:
			print("VOLUME_UPLOAD_SYNC round=", round_, " pending_before=", pending, " released_after=", released)
		var texture_active := is_instance_id_valid(texture_id) and texture.get_width() == 4 and texture.get_depth() == 2
		var passed := typed and artifact and independently_live and released and texture_active
		failures += int(not passed)
		if gpu:
			var stage: String = ["uploaded", "declined", "recovered"][round_]
			var left := Color.LIME if round_ == 2 else Color.RED
			var right := Color.RED if round_ == 2 else Color.LIME
			var rendered := await verify_volume_frame(viewport, stage, left, right)
			var retained := uploaded_id != 0 and is_instance_id_valid(uploaded_id)
			var previous_ok := previous_upload == 0 or (uploaded_id == previous_upload if declined
				else uploaded_id != previous_upload and not is_instance_id_valid(previous_upload))
			print("TEXTURE_VOLUME_GPU_LIFETIME step=", stage, " retained=", retained, " previous_ok=", previous_ok)
			failures += int(not (rendered and retained and previous_ok))
		print("TEXTURE_VOLUME_HANDOFF_ROUND round=", round_, " requested=", expected_size,
			" typed=", typed, " artifact=", artifact, " caller_live=", independently_live,
			" released=", released, " texture_active=", texture_active)
	if texture.has_method("ReleaseManagedReference"):
		texture.call("ReleaseManagedReference")
	texture = null
	var disposed := not is_instance_id_valid(texture_id)
	if gpu:
		material.set_shader_parameter(&"volume", null)
		material.set_shader_parameter(&"has_volume", false)
		var cleared := await verify_volume_frame(viewport, "cleared", Color(0, 0, 0, 0), Color(0, 0, 0, 0))
		var gpu_released := uploaded_id != 0 and not is_instance_id_valid(uploaded_id)
		print("TEXTURE_VOLUME_GPU_RELEASED source=", disposed, " uploaded=", gpu_released)
		failures += int(not (cleared and gpu_released))
		viewport.get_parent().free()
	failures += int(not disposed)
	print("TEXTURE_VOLUME_HANDOFF_END disposed=", disposed)
	print("TEXTURE_VOLUME_HANDOFF_RESULT failures=", failures)
	quit(1 if failures else 0)
