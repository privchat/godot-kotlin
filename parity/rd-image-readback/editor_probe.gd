@tool
extends EditorPlugin

var texture := Texture2DRD.new()
var source := RID()
var update_exit := ERR_BUSY


func _enter_tree() -> void:
	_run.call_deferred()


func _image(color: Color) -> Image:
	var image := Image.create_empty(4, 2, false, Image.FORMAT_RGBA8)
	image.fill(color)
	return image


func _allocated(id: RID) -> void:
	source = id


func _allocate() -> void:
	var format := RDTextureFormat.new()
	format.width = 4
	format.height = 2
	format.format = RenderingDevice.DATA_FORMAT_R8G8B8A8_UNORM
	format.usage_bits = RenderingDevice.TEXTURE_USAGE_SAMPLING_BIT | RenderingDevice.TEXTURE_USAGE_CAN_COPY_FROM_BIT | RenderingDevice.TEXTURE_USAGE_CAN_UPDATE_BIT
	var rd := RenderingServer.get_rendering_device()
	_allocated.call_deferred(rd.texture_create(format, RDTextureView.new(), [_image(Color.RED).get_data()]))


func _updated(code: Error) -> void:
	update_exit = code


func _update() -> void:
	_updated.call_deferred(RenderingServer.get_rendering_device().texture_update(source, 0, _image(Color.GREEN).get_data()))


func _free(id: RID) -> void:
	var rd := RenderingServer.get_rendering_device()
	rd.free_rid(id)


func _wait(check: Callable) -> bool:
	var deadline := Time.get_ticks_msec() + 8000
	while not check.call() and Time.get_ticks_msec() < deadline:
		await get_tree().process_frame
	return check.call()


func _run() -> void:
	RenderingServer.call_on_render_thread(_allocate)
	if not await _wait(func() -> bool: return source.is_valid()):
		get_tree().quit(1)
		return
	texture.texture_rd_rid = source
	var attached := await _wait(func() -> bool: return texture.texture_rd_rid == source)
	var first := texture.get_image()
	RenderingServer.call_on_render_thread(_update)
	var updated := await _wait(func() -> bool: return update_exit != ERR_BUSY)
	var second := texture.get_image()
	var normal := ImageTexture.create_from_image(_image(Color.RED))
	var regular_first := normal.get_image()
	normal.update(_image(Color.GREEN))
	var regular_second := normal.get_image()
	var previous_red := first != null and first.get_pixel(0, 0).is_equal_approx(Color.RED)
	var latest_green := second != null and second.get_pixel(0, 0).is_equal_approx(Color.GREEN)
	var latest_red := second != null and second.get_pixel(0, 0).is_equal_approx(Color.RED)
	var regular_updated := regular_first.get_pixel(0, 0).is_equal_approx(Color.RED) and regular_second.get_pixel(0, 0).is_equal_approx(Color.GREEN)
	var before := "--expect-editor-cache" in OS.get_cmdline_user_args()
	texture.texture_rd_rid = RID()
	var detached := await _wait(func() -> bool: return not texture.texture_rd_rid.is_valid())
	RenderingServer.call_on_render_thread(_free.bind(source))
	var passed := Engine.is_editor_hint() and attached and updated and update_exit == OK and previous_red and regular_updated and detached
	passed = passed and (latest_red and not latest_green if before else latest_green and not latest_red)
	print("RD_IMAGE_EDITOR editor=", Engine.is_editor_hint(), " old_red=", previous_red, " latest_green=", latest_green,
		" regular_updated=", regular_updated, " detached=", detached, " passed=", passed)
	get_tree().quit(0 if passed else 1)
