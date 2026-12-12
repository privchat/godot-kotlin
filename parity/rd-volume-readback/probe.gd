extends SceneTree

const FIXTURE := "res://scripts/kotlin_rd_volume_readback.kt"
const PALETTE := [Color.RED, Color.GREEN, Color.BLUE, Color.CYAN, Color.YELLOW]
const EXTENTS := [Vector3i(7, 5, 3), Vector3i(3, 2, 1), Vector3i.ONE]
var sources: Array[RID] = []
var disposed: Array[bool] = []


func _initialize() -> void:
	_run.call_deferred()


func _wait_until(check: Callable) -> bool:
	var deadline := Time.get_ticks_msec() + 8000
	while not check.call() and Time.get_ticks_msec() < deadline:
		await process_frame
	return check.call()


func _raw_data(start: int, bgra: bool) -> PackedByteArray:
	var bytes := PackedByteArray()
	var index := start
	for extent in EXTENTS:
		for layer in range(extent.z):
			var image := Image.create_empty(extent.x, extent.y, false, Image.FORMAT_RGBA8)
			var color: Color = PALETTE[index % PALETTE.size()]
			image.fill(Color(color.b, color.g, color.r, color.a) if bgra else color)
			bytes.append_array(image.get_data())
			index += 1
	return bytes


func _expected(start: int) -> Array:
	var bytes := _raw_data(start, false)
	var expected: Array = []
	var offset := 0
	for extent in EXTENTS:
		var slice_size: int = extent.x * extent.y * 4
		for layer in range(extent.z):
			expected.append_array([extent.x, extent.y, Image.FORMAT_RGBA8])
			expected.append_array(Array(bytes.slice(offset, offset + slice_size)))
			offset += slice_size
	return expected


func _allocated(ids: Array[RID]) -> void:
	sources = ids


func _allocate() -> void:
	var rd := RenderingServer.get_rendering_device()
	var ids: Array[RID] = []
	for index in range(3):
		var format := RDTextureFormat.new()
		format.texture_type = RenderingDevice.TEXTURE_TYPE_3D
		format.width = EXTENTS[0].x
		format.height = EXTENTS[0].y
		format.depth = EXTENTS[0].z
		format.mipmaps = EXTENTS.size()
		format.format = RenderingDevice.DATA_FORMAT_B8G8R8A8_UNORM if index == 1 else RenderingDevice.DATA_FORMAT_R8G8B8A8_UNORM
		format.usage_bits = RenderingDevice.TEXTURE_USAGE_SAMPLING_BIT
		if index < 2:
			format.usage_bits |= RenderingDevice.TEXTURE_USAGE_CAN_COPY_FROM_BIT
		ids.append(rd.texture_create(format, RDTextureView.new(), [_raw_data(index, index == 1)]))
	_allocated.call_deferred(ids)


func _freed(live: bool, released: bool) -> void:
	disposed.assign([live, released])


func _free() -> void:
	var rd := RenderingServer.get_rendering_device()
	var live := sources.all(rd.texture_is_valid)
	for source in sources:
		if rd.texture_is_valid(source):
			rd.free_rid(source)
	_freed.call_deferred(live, not sources.any(rd.texture_is_valid))


func _sample(panel: SubViewport, label: String, color: Color) -> bool:
	for frame in range(3):
		await RenderingServer.frame_post_draw
		await process_frame
	var image := panel.get_texture().get_image()
	if not image or image.get_size() != panel.size:
		return false
	var path := OS.get_environment("RD_VOLUME_LOGS").path_join(label + ".png")
	return image.save_png(path) == OK and image.get_pixel(4, 4).is_equal_approx(color)


func _run() -> void:
	var script := load(FIXTURE) as Script
	var fixture := script.new() as Node if script and script.can_instantiate() else null
	if not fixture:
		quit(1)
		return
	root.add_child(fixture)
	var volume := Texture3DRD.new()
	var panel := SubViewport.new()
	panel.size = Vector2i(16, 16)
	panel.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(panel)
	var display := TextureRect.new()
	display.texture = panel.get_texture()
	root.add_child(display)
	var shader := Shader.new()
	shader.code = """shader_type canvas_item;
uniform sampler3D volume : filter_nearest, repeat_disable;
void fragment() {
	COLOR = textureLod(volume, vec3(0.25, 0.25, 0.1), 0.0);
}"""
	var material := ShaderMaterial.new()
	material.shader = shader
	material.set_shader_parameter("volume", volume)
	var swatch := ColorRect.new()
	swatch.size = Vector2(panel.size)
	swatch.material = material
	panel.add_child(swatch)
	var before := "--expect-missing-volume-readback" in OS.get_cmdline_user_args()
	var empty := Array(fixture.call("snapshot", volume)).is_empty()
	var handle := volume.get_rid()
	RenderingServer.call_on_render_thread(_allocate)
	if not await _wait_until(func() -> bool: return not sources.is_empty()) or not sources.all(func(id: RID) -> bool: return id.is_valid()):
		quit(1)
		return
	var passed := empty
	for index in range(sources.size()):
		var name: String = ["rgba", "bgra", "sampling_only"][index]
		fixture.call("attach", volume, sources[index])
		var visible := await _sample(panel, name, PALETTE[index])
		var actual := Array(fixture.call("snapshot", volume))
		var matches := actual == _expected(index)
		var shape := volume.texture_rd_rid == sources[index] and volume.has_mipmaps() and volume.get_rid() == handle
		var expected_read := not before and index < 2
		print("RD_VOLUME_CASE ", name, " matching_slices=", matches, " empty=", actual.is_empty(), " visible=", visible, " stable=", shape)
		passed = passed and visible and shape and (matches if expected_read else actual.is_empty())

	fixture.call("attach", volume, RID())
	var detached := await _wait_until(func() -> bool: return not volume.texture_rd_rid.is_valid())
	var cleared := detached and volume.get_depth() == 0 and Array(fixture.call("snapshot", volume)).is_empty()
	display.free()
	panel.free()
	swatch = null
	material = null
	volume = null
	RenderingServer.call_on_render_thread(_free)
	if not await _wait_until(func() -> bool: return not disposed.is_empty()):
		quit(1)
		return
	var id := fixture.get_instance_id()
	fixture.free()
	var clean := not is_instance_id_valid(id) and disposed.all(func(value: bool) -> bool: return value)
	print("RD_VOLUME_LIFETIME initially_empty=", empty, " cleared=", cleared, " released=", clean)
	passed = passed and cleared and clean
	print("RD_VOLUME_RESULT passed=", passed)
	quit(0 if passed else 1)
