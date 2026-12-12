extends SceneTree

const FIXTURE := "res://scripts/kotlin_rd_volume_readback.kt"
const SIZE := Vector2i(4, 2)
const COLORS := [Color.RED, Color.BLUE, Color.YELLOW]
const UPDATED := [Color.CYAN, Color.GREEN, Color.RED]
var sources: Array[RID] = []
var result: Array[bool] = []


func _initialize() -> void:
	_run.call_deferred()


func _bytes(color: Color, bgra: bool = false) -> PackedByteArray:
	var image := Image.create_empty(SIZE.x, SIZE.y, false, Image.FORMAT_RGBA8)
	image.fill(Color(color.b, color.g, color.r, color.a) if bgra else color)
	return image.get_data()


func _allocated(ids: Array[RID]) -> void:
	sources = ids


func _allocate() -> void:
	var rd := RenderingServer.get_rendering_device()
	var ids: Array[RID] = []
	for is_layered in [false, true]:
		var format := RDTextureFormat.new()
		format.texture_type = RenderingDevice.TEXTURE_TYPE_2D_ARRAY if is_layered else RenderingDevice.TEXTURE_TYPE_2D
		format.array_layers = 2 if is_layered else 1
		format.width = SIZE.x
		format.height = SIZE.y
		format.format = RenderingDevice.DATA_FORMAT_B8G8R8A8_SRGB if is_layered else RenderingDevice.DATA_FORMAT_B8G8R8A8_UNORM
		format.usage_bits = RenderingDevice.TEXTURE_USAGE_CAN_COPY_FROM_BIT | RenderingDevice.TEXTURE_USAGE_CAN_UPDATE_BIT | RenderingDevice.TEXTURE_USAGE_SAMPLING_BIT
		var data: Array[PackedByteArray] = [_bytes(COLORS[1 if is_layered else 0], true)]
		if is_layered:
			data.append(_bytes(COLORS[2], true))
		ids.append(rd.texture_create(format, RDTextureView.new(), data))
	_allocated.call_deferred(ids)


func _record(values: Array[bool]) -> void:
	result = values


func _update() -> void:
	var rd := RenderingServer.get_rendering_device()
	var changed: Array[bool] = [
		rd.texture_update(sources[0], 0, _bytes(UPDATED[0], true)) == OK,
		rd.texture_update(sources[1], 0, _bytes(UPDATED[1], true)) == OK,
		rd.texture_update(sources[1], 1, _bytes(UPDATED[2], true)) == OK,
	]
	_record.call_deferred(changed)


func _free() -> void:
	var rd := RenderingServer.get_rendering_device()
	var live := sources.all(rd.texture_is_valid)
	for id in sources:
		if rd.texture_is_valid(id):
			rd.free_rid(id)
	var checks: Array[bool] = [live, not sources.any(rd.texture_is_valid)]
	_record.call_deferred(checks)


func _wait(check: Callable) -> bool:
	var deadline := Time.get_ticks_msec() + 8000
	while not check.call() and Time.get_ticks_msec() < deadline:
		await process_frame
	return check.call()


func _draw(panel: SubViewport, label: String, colors: Array) -> bool:
	for frame in range(3):
		await RenderingServer.frame_post_draw
		await process_frame
	var image := panel.get_texture().get_image()
	if not image or image.get_size() != panel.size:
		return false
	for i in range(colors.size()):
		if not image.get_pixel(i * 8 + 4, 4).is_equal_approx(colors[i]):
			return false
	return image.save_png(OS.get_environment("RD_IMAGE_LOGS").path_join(label + ".png")) == OK


func _check_images(fixture: Node, flat: Texture2DRD, layered: TextureLayeredRD, colors: Array, label: String, before: bool) -> bool:
	var first := Array(fixture.call("flat_data", flat))
	var second := Array(fixture.call("layer_data", layered, 0))
	var third := Array(fixture.call("layer_data", layered, 1))
	var rgb_order := first == Array(_bytes(colors[0])) and second == Array(_bytes(colors[1])) and third == Array(_bytes(colors[2]))
	var bgra_order := first == Array(_bytes(colors[0], true)) and second == Array(_bytes(colors[1], true)) and third == Array(_bytes(colors[2], true))
	print("RD_IMAGE_DATA ", label, " rgb_order=", rgb_order, " storage_order=", bgra_order)
	return bgra_order if before else rgb_order


func _run() -> void:
	var script := load(FIXTURE) as Script
	var fixture := script.new() as Node if script and script.can_instantiate() else null
	if not fixture:
		quit(1)
		return
	root.add_child(fixture)
	var flat := Texture2DRD.new()
	var layered := Texture2DArrayRD.new()
	var panel := SubViewport.new()
	panel.size = Vector2i(24, 8)
	panel.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(panel)
	var display := TextureRect.new()
	display.texture = panel.get_texture()
	root.add_child(display)
	for i in range(3):
		var shader := Shader.new()
		var sampler := "sampler2D" if i == 0 else "sampler2DArray"
		var coordinate := "UV" if i == 0 else "vec3(UV, %s.0)" % [i - 1]
		shader.code = "shader_type canvas_item; uniform %s pixels : filter_nearest; void fragment() { COLOR = texture(pixels, %s); }" % [sampler, coordinate]
		var material := ShaderMaterial.new()
		material.shader = shader
		material.set_shader_parameter("pixels", flat if i == 0 else layered)
		var tile := ColorRect.new()
		tile.position.x = i * 8
		tile.size = Vector2(8, 8)
		tile.material = material
		panel.add_child(tile)
	var handles: Array[RID] = [flat.get_rid(), layered.get_rid()]
	RenderingServer.call_on_render_thread(_allocate)
	if not await _wait(func() -> bool: return not sources.is_empty()) or not sources.all(func(id: RID) -> bool: return id.is_valid()):
		quit(1)
		return
	fixture.call("attach_images", flat, layered, sources[0], sources[1])
	var before := "--expect-bgra-order" in OS.get_cmdline_user_args()
	var initial_render := await _draw(panel, "initial", COLORS)
	var initial_read := _check_images(fixture, flat, layered, COLORS, "initial", before)
	RenderingServer.call_on_render_thread(_update)
	var changed := await _wait(func() -> bool: return not result.is_empty())
	var updated := changed and result.all(func(value: bool) -> bool: return value)
	var updated_render := await _draw(panel, "updated", UPDATED)
	var updated_read := _check_images(fixture, flat, layered, UPDATED, "updated", before)
	var stable := flat.get_rid() == handles[0] and layered.get_rid() == handles[1]
	fixture.call("attach_images", flat, layered, RID(), RID())
	var detached := await _wait(func() -> bool: return not flat.texture_rd_rid.is_valid() and not layered.texture_rd_rid.is_valid())
	display.free()
	panel.free()
	flat = null
	layered = null
	result.clear()
	RenderingServer.call_on_render_thread(_free)
	var freed := await _wait(func() -> bool: return not result.is_empty())
	var clean := freed and result.all(func(value: bool) -> bool: return value)
	fixture.free()
	print("RD_IMAGE_LIFETIME draw=", initial_render and updated_render, " stable=", stable, " detached=", detached, " released=", clean)
	var passed := initial_render and updated_render and initial_read and updated_read and updated and stable and detached and clean
	print("RD_IMAGE_RESULT passed=", passed)
	quit(0 if passed else 1)
