extends SceneTree

const FIXTURE := "res://scripts/kotlin_rd_texture_bridge.kt"
const WIDTH := 8
const HEIGHT := 4
const TILE := 16
const COMPUTE := """
#version 450
layout(local_size_x = 8, local_size_y = 4, local_size_z = 1) in;
layout(rgba8, set = 0, binding = 0) uniform writeonly image2D output_tex;
void main() {
    ivec2 at = ivec2(gl_GlobalInvocationID.xy);
    vec4 color = at.x < 4 ? vec4(0, 0, 1, 1) : vec4(1, 1, 0, 1);
    imageStore(output_tex, at, color);
}
"""
const ARRAY_SHADER := """
shader_type canvas_item;
uniform sampler2DArray pixels : filter_nearest, repeat_disable;
void fragment() {
    COLOR = texture(pixels, vec3(UV, UV.x < 0.5 ? 0.0 : 1.0));
}
"""
const VOLUME_SHADER := """
shader_type canvas_item;
uniform sampler3D pixels : filter_nearest, repeat_disable;
void fragment() {
    COLOR = texture(pixels, vec3(UV, UV.x < 0.5 ? 0.25 : 0.75));
}
"""

var uploaded: Array[RID] = []
var allocation_thread := 0
var dispatch_thread := 0
var cleanup_thread := 0
var released := false
var source_live := false
var device_live := false
var changed_lock := Mutex.new()
var changed_threads: Array[int] = []


func _initialize() -> void:
	_run.call_deferred()


func _queue(fixture: Node, work: Callable) -> void:
	if fixture.has_method("queue_work"):
		fixture.call("queue_work", work)
	else:
		RenderingServer.call_on_render_thread(work)


func _await_callback(property: StringName) -> bool:
	var deadline := Time.get_ticks_msec() + 8000
	while get(property) == 0 and Time.get_ticks_msec() < deadline:
		await process_frame
	if get(property) != 0:
		return true
	print("RD_BRIDGE_CALLBACK_TIMEOUT ", property)
	return false


func _format(type: RenderingDevice.TextureType, depth: int, layers: int, storage: bool) -> RDTextureFormat:
	var format := RDTextureFormat.new()
	format.texture_type = type
	format.format = RenderingDevice.DATA_FORMAT_R8G8B8A8_UNORM
	format.width = WIDTH
	format.height = HEIGHT
	format.depth = depth
	format.array_layers = layers
	format.usage_bits = RenderingDevice.TEXTURE_USAGE_SAMPLING_BIT
	if storage:
		format.usage_bits |= RenderingDevice.TEXTURE_USAGE_STORAGE_BIT
	return format


func _split(left: Color, right: Color) -> PackedByteArray:
	var image := Image.create_empty(WIDTH, HEIGHT, false, Image.FORMAT_RGBA8)
	image.fill(left)
	image.fill_rect(Rect2i(WIDTH / 2, 0, WIDTH / 2, HEIGHT), right)
	return image.get_data()


func _allocated(flat: RID, replacement: RID, array: RID, volume: RID, thread: int) -> void:
	uploaded.assign([flat, replacement, array, volume])
	allocation_thread = thread


func _dispatched(thread: int) -> void:
	dispatch_thread = thread


func _disposed(live: bool, gone: bool, shared_live: bool, thread: int) -> void:
	source_live = live
	released = gone
	device_live = shared_live
	cleanup_thread = thread


func _texture_changed() -> void:
	changed_lock.lock()
	changed_threads.append(OS.get_thread_caller_id())
	changed_lock.unlock()


func _shader_rect(panel: SubViewport, column: int, shader_code: String, data: Resource) -> ColorRect:
	var shader := Shader.new()
	shader.code = shader_code
	var material := ShaderMaterial.new()
	material.shader = shader
	material.set_shader_parameter("pixels", data)
	var rect := ColorRect.new()
	rect.position = Vector2(column * TILE, 0)
	rect.size = Vector2(TILE, TILE)
	rect.material = material
	panel.add_child(rect)
	return rect


func _frames() -> void:
	for i in range(3):
		await RenderingServer.frame_post_draw
		await process_frame


func _matched_frame(panel: SubViewport, image_name: String, left: Color, right: Color) -> bool:
	await _frames()
	var image := panel.get_texture().get_image()
	if not image or image.get_width() != TILE * 3 or image.get_height() != TILE:
		return false
	image.convert(Image.FORMAT_RGBA8)
	var colors := [[left, right], [Color.RED, Color.GREEN], [Color.RED, Color.GREEN]]
	for y in range(TILE):
		for x in range(TILE * 3):
			var expected: Color = colors[x / TILE][int(x % TILE >= TILE / 2)]
			if not image.get_pixel(x, y).is_equal_approx(expected):
				print("RD_BRIDGE_PIXEL ", image_name, " at=", Vector2i(x, y), " actual=", image.get_pixel(x, y), " expected=", expected)
				return false
	var file := OS.get_environment("RD_BRIDGE_LOGS").path_join(image_name + ".png")
	return image.save_png(file) == OK


func _run() -> void:
	var script := load(FIXTURE) as Script
	var fixture := script.new() as Node if script and script.can_instantiate() else null
	if not fixture:
		quit(1)
		return
	root.add_child(fixture)
	var args := OS.get_cmdline_user_args()
	var expect_stale := "--expect-stale" in args
	var separate := "--separate" in args
	var main_thread := OS.get_thread_caller_id()

	var flat_format := _format(RenderingDevice.TEXTURE_TYPE_2D, 1, 1, true)
	var layers_format := _format(RenderingDevice.TEXTURE_TYPE_2D_ARRAY, 1, 2, false)
	var volume_format := _format(RenderingDevice.TEXTURE_TYPE_3D, 2, 1, false)
	_queue(fixture, Callable(fixture, "allocate").bind(flat_format, layers_format, volume_format,
		RDTextureView.new(), _split(Color.RED, Color.GREEN), _split(Color.MAGENTA, Color.CYAN),
		_split(Color.RED, Color.RED), _split(Color.GREEN, Color.GREEN), Callable(self, "_allocated")))
	if not await _await_callback(&"allocation_thread"):
		quit(1)
		return

	var ids := uploaded.size() == 4 and uploaded.all(func(id: RID) -> bool: return id.is_valid())
	if not ids:
		print("RD_BRIDGE invalid allocation")
		quit(1)
		return
	var flat := Texture2DRD.new()
	var layers := Texture2DArrayRD.new()
	var volume := Texture3DRD.new()
	for texture in [flat, layers, volume]:
		texture.changed.connect(_texture_changed)
	fixture.call("attach", flat, layers, volume, uploaded[0], uploaded[2], uploaded[3])
	await _frames()
	var shape := flat.get_width() == WIDTH and layers.get_layers() == 2 and volume.get_depth() == 2
	var attached := flat.texture_rd_rid == uploaded[0] and layers.texture_rd_rid == uploaded[2] and volume.texture_rd_rid == uploaded[3]

	var panel := SubViewport.new()
	panel.size = Vector2i(TILE * 3, TILE)
	panel.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(panel)
	var display := TextureRect.new()
	display.texture = panel.get_texture()
	display.size = Vector2(TILE * 3, TILE)
	root.add_child(display)
	var flat_view := TextureRect.new()
	flat_view.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	flat_view.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	flat_view.texture = flat
	flat_view.size = Vector2(TILE, TILE)
	panel.add_child(flat_view)
	var array_view := _shader_rect(panel, 1, ARRAY_SHADER, layers)
	var volume_view := _shader_rect(panel, 2, VOLUME_SHADER, volume)

	var initial := await _matched_frame(panel, "initial", Color.RED, Color.GREEN)
	var source := RDShaderSource.new()
	source.source_compute = COMPUTE
	_queue(fixture, Callable(fixture, "dispatch").bind(uploaded[0], source, RDUniform.new(), Callable(self, "_dispatched")))
	if not await _await_callback(&"dispatch_thread"):
		quit(1)
		return
	var computed := await _matched_frame(panel, "computed", Color.BLUE, Color.YELLOW)
	var stayed_attached := flat.texture_rd_rid == uploaded[0]
	fixture.call("attach", flat, layers, volume, uploaded[1], uploaded[2], uploaded[3])
	var replaced := await _matched_frame(panel, "replacement", Color.MAGENTA, Color.CYAN)
	var selected := flat.texture_rd_rid == uploaded[1]
	print("RD_BRIDGE_DRAW attached=", attached, " shape=", shape, " initial=", initial, " computed=", computed,
		" stayed=", stayed_attached, " replaced=", replaced, " selected=", selected)
	var drawing := attached and shape and initial and computed and stayed_attached and replaced and selected

	flat_view.texture = null
	array_view.material = null
	volume_view.material = null
	display.free()
	panel.free()
	await _frames()
	fixture.call("attach", flat, layers, volume, RID(), RID(), RID())
	await _frames()
	var cleared: bool = fixture.call("cleared", flat, layers, volume)
	var zero_dimensions := flat.get_width() == 0 and layers.get_width() == 0 and layers.get_layers() == 0 and volume.get_depth() == 0

	# Hold the renderer until both main-thread requests are issued.
	var barrier := Semaphore.new() if separate else null
	if barrier:
		_queue(fixture, barrier.wait)
	fixture.call("attach", flat, layers, volume, uploaded[0], uploaded[2], uploaded[3])
	fixture.call("attach", flat, layers, volume, RID(), RID(), RID())
	if barrier:
		barrier.post()
	await _frames()
	var ordered: bool = fixture.call("cleared", flat, layers, volume) and flat.get_width() == 0 and layers.get_width() == 0 and volume.get_depth() == 0
	var revived := flat.get_width() == WIDTH and layers.get_layers() == 2 and volume.get_depth() == 2
	changed_lock.lock()
	var main_notifications := changed_threads.size() >= 12 and changed_threads.all(func(thread: int) -> bool: return thread == main_thread)
	changed_lock.unlock()
	var matches := (not cleared and revived == separate and not ordered) if expect_stale else cleared and ordered and not revived
	print("RD_BRIDGE_CLEAR invalid=", cleared, " zero_dimensions=", zero_dimensions, " ordered=", ordered,
		" revived=", revived, " main_notifications=", main_notifications)
	flat = null
	layers = null
	volume = null
	await _frames()
	_queue(fixture, Callable(fixture, "dispose").bind(uploaded[0], uploaded[1], uploaded[2], uploaded[3], Callable(self, "_disposed")))
	if not await _await_callback(&"cleanup_thread"):
		quit(1)
		return
	var threading := dispatch_thread == allocation_thread and cleanup_thread == allocation_thread and (allocation_thread != main_thread) == separate
	var fixture_id := fixture.get_instance_id()
	fixture.free()
	var unloaded := not is_instance_id_valid(fixture_id)
	print("RD_BRIDGE_RELEASE source_live=", source_live, " rids_freed=", released, " device_live=", device_live, " thread=", threading, " fixture_freed=", unloaded)
	var passed := drawing and matches and main_notifications == (not expect_stale or not separate) and zero_dimensions and source_live and released and device_live and threading and unloaded
	print("RD_BRIDGE_RESULT passed=", passed)
	quit(0 if passed else 1)
