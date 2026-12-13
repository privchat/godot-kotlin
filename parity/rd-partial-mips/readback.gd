extends RefCounted

var tree: SceneTree
var output: String
const WIDTH := 8
const HEIGHT := 4
const COLORS := [
	[Color.RED, Color.BLUE, Color.GREEN, Color.WHITE],
	[Color.YELLOW, Color.CYAN, Color.RED, Color.BLUE],
	[Color.BLUE, Color.YELLOW, Color.WHITE, Color.GREEN],
]
var sources: Array[RID] = []
var released := false


func _payload(chain: int, count: int) -> PackedByteArray:
	var bytes := PackedByteArray()
	for mip in range(count):
		var image := Image.create_empty(WIDTH >> mip, maxi(1, HEIGHT >> mip), false, Image.FORMAT_RGBA8)
		image.fill(COLORS[chain][mip])
		bytes.append_array(image.get_data())
	return bytes


func _allocated(ids: Array[RID]) -> void:
	sources = ids


func _allocate() -> void:
	var rd := RenderingServer.get_rendering_device()
	var ids: Array[RID] = []
	for levels in [2, 4]:
		var format := RDTextureFormat.new()
		format.width = WIDTH
		format.height = HEIGHT
		format.mipmaps = levels
		format.format = RenderingDevice.DATA_FORMAT_R8G8B8A8_UNORM
		format.usage_bits = RenderingDevice.TEXTURE_USAGE_CAN_COPY_FROM_BIT | RenderingDevice.TEXTURE_USAGE_SAMPLING_BIT
		ids.append(rd.texture_create(format, RDTextureView.new(), [_payload(0, levels)]))
		format.texture_type = RenderingDevice.TEXTURE_TYPE_2D_ARRAY
		format.array_layers = 2
		ids.append(rd.texture_create(format, RDTextureView.new(), [_payload(1, levels), _payload(2, levels)]))
	_allocated.call_deferred(ids)


func _finished_release(value: bool) -> void:
	released = value


func _release() -> void:
	var rd := RenderingServer.get_rendering_device()
	var live := sources.all(rd.texture_is_valid)
	for id in sources:
		if rd.texture_is_valid(id):
			rd.free_rid(id)
	_finished_release.call_deferred(live and not sources.any(rd.texture_is_valid))


func _wait(check: Callable) -> bool:
	var deadline := Time.get_ticks_msec() + 8000
	while not check.call() and Time.get_ticks_msec() < deadline:
		await tree.process_frame
	return check.call()


func _capture(panel: SubViewport, label: String) -> bool:
	for frame in range(3):
		await RenderingServer.frame_post_draw
		await tree.process_frame
	var image := panel.get_texture().get_image()
	if not image or image.get_size() != panel.size:
		return false
	for tile in range(3):
		for mip in range(2):
			if not image.get_pixel(tile * 8 + 4, mip * 8 + 4).is_equal_approx(COLORS[tile][mip]):
				return false
	return image.save_png(output.path_join(label + ".png")) == OK


func _check(fixture: Node, flat: Texture2DRD, layered: TextureLayeredRD, levels: int, label: String) -> bool:
	var data := [Array(fixture.call("flat_data", flat)), Array(fixture.call("layer_data", layered, 0)),
		Array(fixture.call("layer_data", layered, 1))]
	var matches := true
	var all_empty := true
	for index in range(data.size()):
		matches = matches and levels > 0 and data[index] == Array(_payload(index, levels))
		all_empty = all_empty and data[index].is_empty()
	var shape := true
	if matches:
		for image in [flat.get_image(), layered.get_layer_data(0), layered.get_layer_data(1)]:
			shape = shape and image.get_size() == Vector2i(WIDTH, HEIGHT)
			shape = shape and image.get_mipmap_count() == levels - 1
	print("RD_PARTIAL_CASE ", label, " exact=", matches, " empty=", all_empty, " shape=", shape)
	return (matches and shape) if levels > 0 else all_empty


func run(root: Window, fixture_path: String, destination: String, before: bool) -> bool:
	tree = root.get_tree()
	output = destination
	var script := load(fixture_path) as Script
	var fixture := script.new() as Node if script and script.can_instantiate() else null
	if not fixture:
		return false
	root.add_child(fixture)
	var flat := Texture2DRD.new()
	var layered := Texture2DArrayRD.new()
	var panel := SubViewport.new()
	panel.size = Vector2i(24, 16)
	panel.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(panel)
	var display := TextureRect.new()
	display.texture = panel.get_texture()
	root.add_child(display)
	for tile in range(3):
		var sampler := "sampler2D" if tile == 0 else "sampler2DArray"
		var coord := "UV" if tile == 0 else "vec3(UV, %d.0)" % [tile - 1]
		var shader := Shader.new()
		shader.code = """shader_type canvas_item;
uniform %s pixels : filter_nearest_mipmap;
uniform float level;
void fragment() { COLOR = textureLod(pixels, %s, level); }""" % [sampler, coord]
		for mip in range(2):
			var material := ShaderMaterial.new()
			material.shader = shader
			material.set_shader_parameter("pixels", flat if tile == 0 else layered)
			material.set_shader_parameter("level", float(mip))
			var rect := ColorRect.new()
			rect.position = Vector2(tile * 8, mip * 8)
			rect.size = Vector2(8, 8)
			rect.material = material
			panel.add_child(rect)
	var flat_handle := flat.get_rid()
	var layered_handle := layered.get_rid()
	RenderingServer.call_on_render_thread(_allocate)
	if not await _wait(func() -> bool: return not sources.is_empty()) or not sources.all(func(id: RID) -> bool: return id.is_valid()):
		display.free()
		panel.free()
		fixture.free()
		if not sources.is_empty():
			RenderingServer.call_on_render_thread(_release)
		return false
	fixture.call("attach_images", flat, layered, sources[0], sources[1])
	var partial_pixels := await _capture(panel, "partial")
	var partial := _check(fixture, flat, layered, -1 if before else 1, "partial")
	fixture.call("attach_images", flat, layered, sources[2], sources[3])
	var complete_pixels := await _capture(panel, "complete")
	var complete := _check(fixture, flat, layered, 4, "complete")
	var stable := flat.get_rid() == flat_handle and layered.get_rid() == layered_handle
	fixture.call("attach_images", flat, layered, RID(), RID())
	var detached := await _wait(func() -> bool: return not flat.texture_rd_rid.is_valid() and not layered.texture_rd_rid.is_valid())
	display.free()
	panel.free()
	flat = null
	layered = null
	RenderingServer.call_on_render_thread(_release)
	var clean := await _wait(func() -> bool: return released)
	fixture.free()
	print("RD_PARTIAL_LIFETIME drawn=", partial_pixels and complete_pixels, " stable=", stable, " detached=", detached, " released=", clean)
	var passed := partial and complete and partial_pixels and complete_pixels and stable and detached and clean
	print("RD_PARTIAL_RESULT passed=", passed)
	return passed
