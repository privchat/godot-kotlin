@tool
extends EditorPlugin

var replies: Dictionary
var source: ImageTexture


func _enter_tree() -> void:
	replies = {}
	_run.call_deferred()


func _run() -> void:
	var filesystem := EditorInterface.get_resource_filesystem()
	var deadline := Time.get_ticks_msec() + 12000
	while filesystem.is_scanning() and Time.get_ticks_msec() < deadline:
		await get_tree().process_frame
	var rd := RenderingServer.get_rendering_device()
	if filesystem.is_scanning() or rd == null:
		print("PASSIVE_PREVIEW_RESULT failures=1 ready=", not filesystem.is_scanning(), " rd=", rd != null)
		get_tree().quit(1)
		return
	var wait_file := OS.get_environment("GODOT_KOTLIN_PREVIEW_WAIT_FILE")
	if not wait_file.is_empty():
		await _stop_with_draw_waiting(wait_file)
		return
	var image := Image.create(64, 32, false, Image.FORMAT_RGBA8)
	image.fill(Color.RED)
	image.fill_rect(Rect2i(32, 0, 32, 32), Color.GREEN)
	source = ImageTexture.create_from_image(image)
	var service := EditorInterface.get_resource_previewer()
	var started := Time.get_ticks_msec()
	service.queue_edited_resource_preview(source, self, &"_receive", &"initial")
	var deferred := not replies.has(&"initial")
	var initial := await _wait(&"initial")
	service.queue_edited_resource_preview(source, self, &"_receive", &"repeat")
	var repeat := await _wait(&"repeat")
	var same_texture: bool = initial and repeat and replies[&"initial"] == replies[&"repeat"]
	var mesh := BoxMesh.new()
	var material := StandardMaterial3D.new()
	material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	material.albedo_color = Color.RED
	mesh.material = material
	service.queue_edited_resource_preview(mesh, self, &"_receive", &"mesh")
	var mesh_readback := await _wait(&"mesh")
	var okay: bool = deferred and same_texture and mesh_readback
	print("PASSIVE_PREVIEW_GPU adapter=", rd.get_device_name(), " deferred=", deferred,
		" initial=", initial, " repeat=", repeat, " same_texture=", same_texture,
		" mesh_readback=", mesh_readback, " elapsed_ms=", Time.get_ticks_msec() - started)
	print("PASSIVE_PREVIEW_RESULT failures=", int(not okay))
	get_tree().quit(int(not okay))


func _stop_with_draw_waiting(wait_file: String) -> void:
	RenderingServer.render_loop_enabled = false
	var mesh := BoxMesh.new()
	EditorInterface.get_resource_previewer().queue_edited_resource_preview(mesh, self, &"_receive", &"aborted")
	var deadline := Time.get_ticks_msec() + 8000
	while not FileAccess.file_exists(wait_file) and Time.get_ticks_msec() < deadline:
		await get_tree().process_frame
	var pending := FileAccess.file_exists(wait_file) and not replies.has(&"aborted")
	print("PASSIVE_PREVIEW_STOP drawing=", RenderingServer.render_loop_enabled, " pending=", pending)
	get_tree().quit(int(not pending))


func _wait(label: StringName) -> bool:
	var deadline := Time.get_ticks_msec() + 8000
	while not replies.has(label) and Time.get_ticks_msec() < deadline:
		await get_tree().process_frame
	return replies.get(label, 0) != 0


func _receive(_key: String, texture: Texture2D, _small: Texture2D, label: StringName) -> void:
	replies[label] = 0
	if texture == null:
		return
	var pixels := texture.get_image()
	if pixels == null or pixels.get_width() < 4 or pixels.get_height() < 4:
		return
	var center := pixels.get_height() / 2
	if label == &"mesh":
		var middle := pixels.get_pixel(pixels.get_width() / 2, center)
		if middle.r > 0.8 and middle.g < 0.1 and middle.b < 0.1 and middle.a > 0.9 and Thread.is_main_thread():
			replies[label] = texture.get_instance_id()
		return
	var left := pixels.get_pixel(pixels.get_width() / 4, center)
	var right := pixels.get_pixel(3 * pixels.get_width() / 4, center)
	if left.is_equal_approx(Color.RED) and right.is_equal_approx(Color.GREEN) and Thread.is_main_thread():
		replies[label] = texture.get_instance_id()
