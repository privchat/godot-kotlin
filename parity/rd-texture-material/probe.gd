extends SceneTree

const FIXTURE := "res://scripts/kotlin_rd_texture_bridge.kt"
const TILE := 16
const MODES := [
	RenderingDevice.TEXTURE_TYPE_2D, RenderingDevice.TEXTURE_TYPE_2D_ARRAY,
	RenderingDevice.TEXTURE_TYPE_CUBE, RenderingDevice.TEXTURE_TYPE_CUBE_ARRAY,
	RenderingDevice.TEXTURE_TYPE_3D,
]
const SAMPLERS := ["sampler2D", "sampler2DArray", "samplerCube", "samplerCubeArray", "sampler3D"]
const COORDS := [
	"UV", "vec3(UV, 0.0)", "vec3(1.0, 2.0 * UV - 1.0)",
	"vec4(1.0, 2.0 * UV - 1.0, 0.0)", "vec3(UV, 0.25)",
]
const COLORS := [Color.RED, Color.GREEN, Color.BLUE, Color.YELLOW, Color.CYAN]
const ALTERNATE := [Color.CYAN, Color.YELLOW, Color.GREEN, Color.BLUE, Color.RED]
const ARRAY_LAYERS := [1, 2, 6, 12, 1]

var sources: Array[RID] = []
var validation := not OS.get_environment("RD_VALIDATION_LOGS").is_empty()
var ready := false
var disposal: Array[bool] = []


func _initialize() -> void:
	_run.call_deferred()


func _allocated(ids: Array[RID]) -> void:
	sources = ids
	ready = true


func _create() -> void:
	var device := RenderingServer.get_rendering_device()
	var ids: Array[RID] = []
	for colors in [COLORS, ALTERNATE]:
		for i in range(MODES.size()):
			var format := RDTextureFormat.new()
			format.texture_type = MODES[i]
			format.width = 4
			format.height = 4
			format.depth = 2 if i == 4 else 1
			format.array_layers = ARRAY_LAYERS[i]
			format.format = RenderingDevice.DATA_FORMAT_R8G8B8A8_UNORM
			format.usage_bits = RenderingDevice.TEXTURE_USAGE_SAMPLING_BIT
			var image := Image.create_empty(4, 4, false, Image.FORMAT_RGBA8)
			image.fill(colors[i])
			var pixels := image.get_data()
			var data: Array[PackedByteArray] = []
			for layer in range(format.array_layers):
				data.append(pixels + pixels if i == 4 else pixels)
			ids.append(device.texture_create(format, RDTextureView.new(), data))
	if validation:
		var format := RDTextureFormat.new()
		format.width = 4
		format.height = 4
		format.format = RenderingDevice.DATA_FORMAT_R8G8B8A8_UNORM
		format.usage_bits = RenderingDevice.TEXTURE_USAGE_STORAGE_BIT
		ids.append(device.texture_create(format, RDTextureView.new()))
		ids.append(device.texture_create_shared(RDTextureView.new(), ids[0]))
		format.usage_bits = RenderingDevice.TEXTURE_USAGE_SAMPLING_BIT
		format.format = RenderingDevice.DATA_FORMAT_R32_UINT
		ids.append(device.texture_create(format, RDTextureView.new()))
		format.format = RenderingDevice.DATA_FORMAT_R8G8B8A8_UNORM
		format.texture_type = RenderingDevice.TEXTURE_TYPE_2D_ARRAY
		format.array_layers = 6
		ids.append(device.texture_create(format, RDTextureView.new()))
	_allocated.call_deferred(ids)


func _disposed(live: bool, freed: bool) -> void:
	disposal.assign([live, freed])


func _free_sources() -> void:
	var device := RenderingServer.get_rendering_device()
	var live := sources.all(device.texture_is_valid)
	for index in range(sources.size() - 1, -1, -1):
		var id := sources[index]
		if device.texture_is_valid(id):
			device.free_rid(id)
	_disposed.call_deferred(live, not sources.any(device.texture_is_valid))


func _wait(check: Callable) -> bool:
	var deadline := Time.get_ticks_msec() + 8000
	while not check.call() and Time.get_ticks_msec() < deadline:
		await process_frame
	return check.call()


func _frames() -> void:
	for i in range(3):
		await RenderingServer.frame_post_draw
		await process_frame


func _attach(fixture: Node, textures: Array, ids: Array[RID]) -> void:
	fixture.call("attach", textures[0], textures[1], textures[4], ids[0], ids[1], ids[4])
	fixture.call("attach_layered", textures[2], ids[2])
	fixture.call("attach_layered", textures[3], ids[3])


func _sample(panel: SubViewport, label: String, colors: Array) -> bool:
	await _frames()
	var image := panel.get_texture().get_image()
	var width := TILE * MODES.size()
	if not image or image.get_width() != width or image.get_height() != TILE:
		return false
	image.convert(Image.FORMAT_RGBA8)
	var log_env := "RD_VALIDATION_LOGS" if validation else "RD_LIVE_LOGS"
	var file := OS.get_environment(log_env).path_join(label + ".png")
	if image.save_png(file) != OK:
		return false
	for tile in range(MODES.size()):
		var magenta := 0
		var black := 0
		for y in range(TILE):
			for x in range(TILE):
				var pixel := image.get_pixel(tile * TILE + x, y)
				if colors.is_empty():
					magenta += int(pixel.is_equal_approx(Color.MAGENTA))
					black += int(pixel.is_equal_approx(Color.BLACK))
				elif not pixel.is_equal_approx(colors[tile]):
					return false
		if colors.is_empty() and (magenta == 0 or black == 0 or magenta + black != TILE * TILE):
			return false
	return true


func _reject_invalid(fixture: Node, textures: Array, ids: Array[RID], panel: SubViewport) -> bool:
	var expected_rejection := "--expect-invalid-replacement" not in OS.get_cmdline_user_args()
	var passed := true
	var cases := ["storage", "shared", "format", "cube_shape"]
	for i in range(cases.size()):
		var target: Resource = textures[2] if i == 3 else textures[0]
		var handle: RID = target.get_rid()
		var source: RID = target.texture_rd_rid
		var width: int = target.get_width()
		var height: int = target.get_height()
		if i == 3:
			fixture.call("attach_layered", target, sources[10 + i])
		else:
			fixture.call("attach", target, textures[1], textures[4], sources[10 + i], ids[1], ids[4])
		var pixels_ok := await _sample(panel, cases[i], COLORS)
		var preserved: bool = target.texture_rd_rid == source
		var state_ok: bool = target.get_rid() == handle and target.get_width() == width and target.get_height() == height
		print("RD_VALIDATION_CASE ", cases[i], " source_preserved=", preserved, " stable_handle_and_size=", state_ok)
		passed = passed and state_ok and preserved == expected_rejection and (not expected_rejection or pixels_ok)
		if not preserved:
			_attach(fixture, textures, ids)
			await _frames()
	return passed


func _run() -> void:
	var script := load(FIXTURE) as Script
	var fixture := script.new() as Node if script and script.can_instantiate() else null
	if not fixture:
		quit(1)
		return
	root.add_child(fixture)
	var textures := [Texture2DRD.new(), Texture2DArrayRD.new(), TextureCubemapRD.new(), TextureCubemapArrayRD.new(), Texture3DRD.new()]
	var empty_ids: Array[RID] = [RID(), RID(), RID(), RID(), RID()]
	var material_ids: Array[RID] = []
	var panel := SubViewport.new()
	panel.size = Vector2i(TILE * MODES.size(), TILE)
	panel.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(panel)
	var display := TextureRect.new()
	display.texture = panel.get_texture()
	root.add_child(display)
	for i in range(textures.size()):
		var shader := Shader.new()
		shader.code = ("shader_type canvas_item; uniform %s pixels : filter_nearest, repeat_disable; " +
			"void fragment() { COLOR = texture(pixels, %s); }") % [SAMPLERS[i], COORDS[i]]
		var material := ShaderMaterial.new()
		material.shader = shader
		fixture.call("bind_material", material, textures[i])
		var rect := ColorRect.new()
		rect.position.x = i * TILE
		rect.size = Vector2(TILE, TILE)
		rect.material = material
		panel.add_child(rect)
		material_ids.append(textures[i].get_rid())
	var empty := await _sample(panel, "empty", [])
	var empty_read: bool = textures[0].get_image() == null
	RenderingServer.call_on_render_thread(_create)
	if not await _wait(func() -> bool: return ready) or sources.size() != (14 if validation else 10) or not sources.all(func(id: RID) -> bool: return id.is_valid()):
		quit(1)
		return

	var first := sources.slice(0, 5)
	_attach(fixture, textures, first)
	var bound := await _sample(panel, "bound", COLORS)
	var bound_source := true
	for i in range(textures.size()):
		bound_source = bound_source and textures[i].texture_rd_rid == first[i]
	var layer_counts: bool = textures[1].get_layers() == 2 and textures[2].get_layers() == 6 and textures[3].get_layers() == 12 and textures[4].get_depth() == 2

	var validated := await _reject_invalid(fixture, textures, first, panel) if validation else true

	_attach(fixture, textures, empty_ids)
	var cleared := await _sample(panel, "cleared", [])
	var clears_read: bool = textures[0].get_image() == null
	var zero := true
	for texture in textures:
		zero = zero and not texture.texture_rd_rid.is_valid() and texture.get_width() == 0

	var second := sources.slice(5, 10)
	_attach(fixture, textures, second)
	var rebound := await _sample(panel, "rebound", ALTERNATE)
	var held := true
	var rebound_source := true
	for i in range(textures.size()):
		held = held and material_ids[i] == textures[i].get_rid()
		rebound_source = rebound_source and textures[i].texture_rd_rid == second[i]

	print("RD_LIVE_FRAME empty=", empty, " bound=", bound, " cleared=", cleared, " rebound=", rebound)
	print("RD_LIVE_STATE empty_read=", empty_read and clears_read, " zero=", zero, " stable_handle=", held,
		" source=", bound_source and rebound_source, " shape=", layer_counts)
	_attach(fixture, textures, empty_ids)
	await _frames()
	display.free()
	panel.free()
	textures.clear()
	await _frames()
	RenderingServer.call_on_render_thread(_free_sources)
	if not await _wait(func() -> bool: return not disposal.is_empty()):
		quit(1)
		return
	var fixture_id := fixture.get_instance_id()
	fixture.free()
	var cleaned := not is_instance_id_valid(fixture_id)
	print("RD_LIVE_CLEAN caller_owned=", disposal[0], " sources_freed=", disposal[1], " fixture_freed=", cleaned)
	var fixed := "--expect-broken" not in OS.get_cmdline_user_args()
	var pixels_ok := empty and bound and cleared and rebound
	var state_ok := empty_read and clears_read and held
	var detected := pixels_ok and state_ok if fixed else not pixels_ok and not state_ok
	if validation and "--expect-invalid-replacement" in OS.get_cmdline_user_args():
		detected = empty and bound and not cleared and not rebound and state_ok
	var passed := validated and detected and zero and bound_source and rebound_source and layer_counts and disposal[0] and disposal[1] and cleaned
	print("RD_LIVE_RESULT passed=", passed)
	if validation:
		print("RD_VALIDATION_RESULT passed=", passed)
	quit(0 if passed else 1)
