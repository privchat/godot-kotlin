extends SceneTree

const FIXTURE := "res://scripts/kotlin_xr_rate_map.kt"
const SIZE := Vector2i(320, 180)
# The locked RenderingDevice keeps this texture usage bit internal to the renderer.
const RATE_MAP_ATTACHMENT := 1 << 10

var viewport: SubViewport
var failed := false
var uniform := RID()
var variable := RID()
var allocation_thread := 0
var cleanup_thread := 0
var maps_released := false
var callback_checks := 0
var pending := RID()
var retired: Array[RID] = []

func _initialize() -> void:
	verify.call_deferred()

func require(condition: bool, message: String) -> void:
	if not condition:
		failed = true
		print("XR_VRS_FAILURE ", message)

func verify() -> void:
	var adapter := load(FIXTURE).new() as XRInterfaceExtension
	if adapter == null:
		quit(1)
		return
	var previous: XRInterface = XRServer.primary_interface
	XRServer.add_interface(adapter)
	require(XRServer.find_interface(adapter.get_name()) == adapter, "registration")
	XRServer.primary_interface = adapter
	var rd := RenderingServer.get_rendering_device()
	if "--require-rendering-device" in OS.get_cmdline_user_args():
		if rd == null or not rd.has_feature(RenderingDevice.SUPPORTS_RASTERIZATION_RATE_MAP):
			require(false, "Metal rasterization rate map unavailable")
		else:
			await exercise_renderer(adapter, rd)
	else:
		require(rd == null, "headless must not initialize RenderingDevice")
		adapter.call("configure_rate_map", XRInterface.XR_VRS_TEXTURE_FORMAT_UNIFIED, RID())
		for frame in range(4):
			await process_frame
		require(adapter.call("format_calls") == 0 and adapter.call("texture_calls") == 0, "headless dispatch")
		print("XR_VRS_HEADLESS no_dispatch=", not failed)
	XRServer.primary_interface = previous
	XRServer.remove_interface(adapter)
	require(XRServer.find_interface(adapter.get_name()) == null and XRServer.primary_interface == previous, "XR registry restoration")
	var reference: WeakRef = weakref(adapter)
	if adapter.has_method("ReleaseManagedReference"):
		adapter.call("ReleaseManagedReference")
	adapter = null
	finish.call_deferred(reference)

func finish(reference: WeakRef) -> void:
	for frame in range(8):
		await process_frame
	require(reference.get_ref() == null, "script lifetime")
	print("XR_VRS_RESULT failures=", int(failed))
	quit(int(failed))

func allocate_maps(rd: RenderingDevice) -> void:
	allocation_thread = OS.get_thread_caller_id()
	var device := rd.get_driver_resource(RenderingDevice.DRIVER_RESOURCE_LOGICAL_DEVICE, RID(), 0)
	uniform = import_map(rd, device, 0)
	variable = import_map(rd, device, 1)

func release_maps(rd: RenderingDevice) -> void:
	cleanup_thread = OS.get_thread_caller_id()
	maps_released = true
	for rid in [uniform, variable, pending]:
		if rid.is_valid():
			rd.free_rid(rid)
			maps_released = maps_released and not rd.texture_is_valid(rid)

func prepare_map(rd: RenderingDevice, density: int) -> void:
	require(OS.get_thread_caller_id() == allocation_thread, "replacement thread")
	var device := rd.get_driver_resource(RenderingDevice.DRIVER_RESOURCE_LOGICAL_DEVICE, RID(), 0)
	pending = import_map(rd, device, density)
	require(pending.is_valid() and rd.texture_is_valid(pending) and not retired.has(pending)
		and pending != variable and pending != uniform, "replacement identity")

func retire_map(rd: RenderingDevice) -> void:
	require(OS.get_thread_caller_id() == allocation_thread, "retirement thread")
	require(rd.texture_is_valid(variable) and rd.texture_is_valid(pending), "live pair")
	rd.free_rid(variable)
	retired.append(variable)
	variable = pending
	pending = RID()
	for old in retired:
		require(not rd.texture_is_valid(old), "stale RID revived")
	require(rd.texture_is_valid(variable) and rd.texture_is_valid(uniform), "unrelated map freed")

const STREAM_FRAMES := 12
var delivered := {}
var live_count := -1

func collect_pixels(data: PackedByteArray, step: String) -> void:
	accept_pixels.call_deferred(step, data)

func accept_pixels(step: String, data: PackedByteArray) -> void:
	require(not delivered.has(step) and data.size() == SIZE.x * SIZE.y * 4, "invalid async image")
	if data.size() == SIZE.x * SIZE.y * 4:
		var image := Image.create_from_data(SIZE.x, SIZE.y, false, Image.FORMAT_RGBA8, data)
		save_frame(image, step)
		# The non-transparent ViewportTexture exposes RGB. The underlying
		# render target has zero alpha on the clear color. Keep the raw PNG.
		image.convert(Image.FORMAT_RGB8)
		image.convert(Image.FORMAT_RGBA8)
		delivered[step] = digest_frame(image)

func measure_live_maps() -> void:
	var count: int = ClassDB.class_call_static(&"XrRateMapFixture", &"live_maps")
	set_deferred("live_count", count)

func stream_step(adapter: XRInterfaceExtension, rd: RenderingDevice, targets: Array[RID], index: int) -> void:
	require(OS.get_thread_caller_id() == allocation_thread, "stream thread")
	if index > 0:
		var calls: int = adapter.call("texture_calls")
		require(calls == 4 and adapter.call("pending_rate_map_queries") == 0, "stream handoff")
		for lane in range(2):
			var texture := RenderingServer.texture_get_rd_texture(targets[lane])
			var key := ("stream-" if lane == 0 else "aux-") + str(index - 1)
			require(rd.texture_get_data_async(texture, 0, collect_pixels.bind(key)) == OK, "queue readback")
	if index == STREAM_FRAMES:
		return
	prepare_map(rd, index % 2)
	if not pending.is_valid() or pending == variable or pending == uniform:
		return
	# No frame wait, force_sync or immediate readback between submissions.
	# Both viewports completed the CPU callbacks for the previous offer.
	adapter.call("configure_rate_map", XRInterface.XR_VRS_TEXTURE_FORMAT_RASTERIZATION_RATE_MAP, pending)
	retire_map(rd)
	var live: int = ClassDB.class_call_static(&"XrRateMapFixture", &"live_maps")
	print("XR_VRS_QUEUE index=", index, " active=", variable.get_id(), " old=", retired.back().get_id(),
		" live=", live, " thread=", allocation_thread)

func stream_maps(adapter: XRInterfaceExtension, rd: RenderingDevice, peer: SubViewport,
		baseline: String, half_rate: String, full_peer: String, half_peer: String) -> void:
	var targets: Array[RID] = [viewport.get_texture().get_rid(), peer.get_texture().get_rid()]
	viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	peer.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	# This signal fires just before the server queues each draw. Keep all RID
	# writes and disposal in that same queue, including in separate mode.
	for index in range(STREAM_FRAMES + 1):
		await RenderingServer.frame_pre_draw
		RenderingServer.call_on_render_thread(stream_step.bind(adapter, rd, targets, index))
	for frame in range(90):
		await process_frame
		if delivered.size() == 2 * STREAM_FRAMES:
			break
	for index in range(STREAM_FRAMES):
		require(delivered.get("stream-%d" % index) == (baseline if index % 2 == 0 else half_rate), "stream pixels")
		require(delivered.get("aux-%d" % index) == (full_peer if index % 2 == 0 else half_peer), "aux pixels")
	print("XR_VRS_ASYNC images=", delivered.size(), " passed=", not failed)

func rotate_maps(adapter: XRInterfaceExtension, rd: RenderingDevice, baseline: String, half_rate: String) -> void:
	var original := viewport.get_instance_id()
	var peer := make_viewport(true)
	var peer_id := peer.get_instance_id()
	require(peer.get_texture().get_rid() != viewport.get_texture().get_rid(), "shared color target")
	peer.vrs_mode = Viewport.VRS_XR
	# Prime both pipelines before counting single-frame deliveries.
	await process_frame
	await RenderingServer.frame_post_draw
	viewport.render_target_update_mode = SubViewport.UPDATE_DISABLED
	peer.render_target_update_mode = SubViewport.UPDATE_DISABLED
	RenderingServer.force_sync()
	var full_peer := ""
	var half_peer := ""
	for index in range(8):
		var density := index % 2
		RenderingServer.call_on_render_thread(prepare_map.bind(rd, density))
		RenderingServer.force_sync()
		if not pending.is_valid() or pending == variable or pending == uniform:
			break
		var use_peer := index != 3
		peer.vrs_mode = Viewport.VRS_XR if use_peer else Viewport.VRS_DISABLED
		adapter.call("configure_rate_map", XRInterface.XR_VRS_TEXTURE_FORMAT_RASTERIZATION_RATE_MAP, pending)
		viewport.render_target_update_mode = SubViewport.UPDATE_ONCE
		peer.render_target_update_mode = SubViewport.UPDATE_ONCE
		await process_frame
		await RenderingServer.frame_post_draw
		RenderingServer.force_sync()
		var calls: int = adapter.call("texture_calls")
		print("XR_VRS_PAIR index=", index, " peer=", use_peer, " calls=", calls)
		# Mobile checks the rate map both for the framebuffer and for pipeline selection.
		if calls != (4 if use_peer else 2) or adapter.call("callback_thread") != allocation_thread:
			require(false, "replacement was not consumed")
			break
		# SubViewport keeps the configured UPDATE_ONCE. Only the server disables
		# further drawing, so measure the following idle frame instead.
		await process_frame
		await RenderingServer.frame_post_draw
		RenderingServer.force_sync()
		var idle: int = adapter.call("texture_calls") - calls
		require(idle == 0 and adapter.call("pending_rate_map_queries") == 0, "pair draw incomplete")
		print("XR_VRS_IDLE index=", index, " extra=", idle)
		var result := read_frame(viewport, "swap-%d" % index)
		var second := read_frame(peer, "peer-%d" % index)
		if index == 0:
			full_peer = second
		if index == 1:
			half_peer = second
		require(peer.get_instance_id() == peer_id and second != result
			and second == (half_peer if use_peer and density == 1 else full_peer), "peer density")
		require(result == (baseline if density == 0 else half_rate), "retired texture still sampled")
		RenderingServer.call_on_render_thread(retire_map.bind(rd))
		RenderingServer.force_sync()

		require(viewport.get_instance_id() == original and viewport.vrs_mode == Viewport.VRS_XR
			and XRServer.primary_interface == adapter and retired.size() == index + 1, "viewport continuity")
		print("XR_VRS_SWAP index=", index, " density=", density, " retired=", retired.size(),
			" active=", variable.get_id(), " old=", retired.back().get_id(), " thread=", allocation_thread,
			" passed=", not failed)

	require(not half_peer.is_empty() and full_peer != half_peer, "peer unchanged")
	await stream_maps(adapter, rd, peer, baseline, half_rate, full_peer, half_peer)
	peer.get_parent().free()
	viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	adapter.call("configure_rate_map", XRInterface.XR_VRS_TEXTURE_FORMAT_RASTERIZATION_RATE_MAP, uniform)
	var solo := await capture("survivor")
	require(not is_instance_id_valid(peer_id) and viewport.get_instance_id() == original
		and solo == baseline and adapter.call("texture_calls") > 0, "peer removal")
	print("XR_VRS_SURVIVOR released=", not is_instance_id_valid(peer_id), " passed=", not failed)

func check_callback(adapter: XRInterfaceExtension, expected: bool) -> void:
	var caller: int = adapter.call("callback_thread")
	require(caller == (allocation_thread if expected else 0), "unexpected callback thread")
	callback_checks += 1

# Stop new format callbacks before withdrawing a rejected query. This is a
# borrowed RID, so the device owner alone is responsible for its lifetime.
func cancel_on_reader(adapter: XRInterfaceExtension, rd: RenderingDevice) -> void:
	require(OS.get_thread_caller_id() == allocation_thread, "cancellation thread")
	require(adapter.call("cancel_rate_map_query"), "no query to cancel")
	require(not adapter.call("cancel_rate_map_query"), "double cancellation")
	require(rd.texture_is_valid(variable) and rd.texture_is_valid(uniform), "cancellation freed map")

func withdraw_declined(adapter: XRInterfaceExtension, rd: RenderingDevice, separate: bool, phase: String) -> void:
	viewport.vrs_mode = Viewport.VRS_DISABLED
	RenderingServer.force_sync()
	var before: int = adapter.call("pending_rate_map_queries")
	if separate:
		require(not adapter.call("cancel_rate_map_query"), "foreign reader cancelled")
	RenderingServer.call_on_render_thread(cancel_on_reader.bind(adapter, rd))
	RenderingServer.force_sync()
	var after: int = adapter.call("pending_rate_map_queries")
	require(before == 1 and after == 0 and adapter.call("texture_calls") == 0, "reader cancellation")
	print("XR_VRS_CANCEL phase=", phase, " before=", before, " after=", after, " passed=", not failed)
	viewport.vrs_mode = Viewport.VRS_XR

# Hand off immutable Metal attachments while the original RID owners still
# retain them. Native handles are borrowed, never used as local Godot RIDs.
var geometry := [0, 0]
var source_device := 0
var source_queue := 0
var source_maps: Array[int] = []
var local_maps: Array[RID] = []
var local_rd: RenderingDevice

func collect_handles(rd: RenderingDevice) -> void:
	require(OS.get_thread_caller_id() == allocation_thread, "foreign handle reader")
	source_device = rd.get_driver_resource(RenderingDevice.DRIVER_RESOURCE_LOGICAL_DEVICE, RID(), 0)
	source_queue = rd.get_driver_resource(RenderingDevice.DRIVER_RESOURCE_COMMAND_QUEUE, RID(), 0)
	for rid in [uniform, variable]:
		source_maps.append(rd.get_driver_resource(RenderingDevice.DRIVER_RESOURCE_TEXTURE, rid, 0))

func acquire_local_maps(rd: RenderingDevice) -> void:
	RenderingServer.call_on_render_thread(collect_handles.bind(rd))
	RenderingServer.force_sync()
	if source_device == 0 or source_queue == 0 or source_maps.size() != 2 or source_maps.has(0) or source_maps[0] == source_maps[1]:
		require(false, "missing source handles")
		return
	local_rd = RenderingServer.create_local_rendering_device()
	if local_rd == null:
		require(false, "no local Metal device")
		return
	var device := local_rd.get_driver_resource(RenderingDevice.DRIVER_RESOURCE_LOGICAL_DEVICE, RID(), 0)
	var queue := local_rd.get_driver_resource(RenderingDevice.DRIVER_RESOURCE_COMMAND_QUEUE, RID(), 0)
	if device != source_device or queue == 0 or queue == source_queue:
		require(false, "requires same device with independent queue")
		return
	for native in source_maps:
		var rid := local_rd.texture_create_from_extension(RenderingDevice.TEXTURE_TYPE_2D,
			RenderingDevice.DATA_FORMAT_R8_UINT, RenderingDevice.TEXTURE_SAMPLES_1, RATE_MAP_ATTACHMENT,
			native, SIZE.x, SIZE.y, 1, 1, 1)
		if not rid.is_valid():
			require(false, "local import")
			return
		local_maps.append(rid)
		require(local_rd.get_driver_resource(RenderingDevice.DRIVER_RESOURCE_TEXTURE, rid, 0) == native, "map mismatch")
	# Both imports are live, and the main render thread has drained its callback.
	# The fixture owns its encoders and waits for completion before returning.
	if not failed:
		var measured: int = ClassDB.class_call_static(&"XrRateMapFixture", &"sample_queues",
			source_queue, queue, source_maps[0], source_maps[1])
		print("XR_STAGE_OVERLAP controls=2 trials=8 observed=", measured)
		require(measured > 0 and measured <= 8, "no measured vertex/fragment overlap")
	source_maps.clear()
	print("XR_DUAL_IMPORT same_device=true distinct_queue=true retained=", local_maps.size())

func draw_local_map(attachment: RID, density: int) -> void:
	var rd := local_rd
	var source := RDShaderSource.new()
	source.source_vertex = """
#version 450
layout(location=0) out float screen_x;
void main() {
	vec2 p = vec2((gl_VertexIndex << 1) & 2, gl_VertexIndex & 2);
	screen_x = p.x * 320.0;
	gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0);
}
"""
	source.source_fragment = """
#version 450
layout(location=0) in float screen_x;
layout(location=0) out vec4 color;
void main() {
	color = screen_x < 224.0 ? vec4(1,0,0,1) : vec4(0,1,0,1);
}
"""
	var format := RDTextureFormat.new()
	format.width = SIZE.x
	format.height = SIZE.y
	format.format = RenderingDevice.DATA_FORMAT_R8G8B8A8_UNORM
	format.usage_bits = RenderingDevice.TEXTURE_USAGE_COLOR_ATTACHMENT_BIT | RenderingDevice.TEXTURE_USAGE_CAN_COPY_FROM_BIT
	var target := rd.texture_create(format, RDTextureView.new())
	var fb := rd.framebuffer_create([target, attachment])
	var shader := rd.shader_create_from_spirv(rd.shader_compile_spirv_from_source(source, false))
	var blend := RDPipelineColorBlendState.new()
	blend.attachments = [RDPipelineColorBlendStateAttachment.new()]
	var pipeline := rd.render_pipeline_create(shader, rd.framebuffer_get_format(fb),
		RenderingDevice.INVALID_FORMAT_ID, RenderingDevice.RENDER_PRIMITIVE_TRIANGLES,
		RDPipelineRasterizationState.new(), RDPipelineMultisampleState.new(),
		RDPipelineDepthStencilState.new(), blend)
	if pipeline.is_valid():
		var draw := rd.draw_list_begin(fb, RenderingDevice.DRAW_CLEAR_COLOR_0, [Color.BLACK])
		rd.draw_list_bind_render_pipeline(draw, pipeline)
		rd.draw_list_draw(draw, false, 1, 3)
		rd.draw_list_end()
		rd.submit()
		rd.sync()
		var bytes := rd.texture_get_data(target, 0)
		var image := Image.create_from_data(SIZE.x, SIZE.y, false, Image.FORMAT_RGBA8, bytes)
		# Use the CPU-side Metal mapping, not the fragment coordinate or a nominal rate.
		var width: int = geometry[density] >> 16
		var boundary: int = geometry[density] & 0xffff
		print("XR_DUAL_GEOMETRY density=", density, " width=", width, " boundary=", boundary)
		var valid := width > boundary and boundary > 160 and width <= SIZE.x
		require(valid, "rate map geometry")
		width = clampi(width, 1, SIZE.x)
		boundary = clampi(boundary, 0, width)
		image.crop(width, SIZE.y)
		var expected := Image.create_empty(width, SIZE.y, false, Image.FORMAT_RGBA8)
		expected.fill(Color.GREEN)
		expected.fill_rect(Rect2i(0, 0, boundary, SIZE.y), Color.RED)
		require(image.get_data() == expected.get_data(), "local density pixels")
		var path := OS.get_environment("GODOT_KOTLIN_SHOT_DIR").path_join("local-%d.png" % density)
		require(image.save_png(path) == OK, "local image")
		print("XR_DUAL_DRAW density=", density, " bytes=", image.get_data().size(), " hash=", image.get_data().hex_encode().sha256_text())
	else:
		require(false, "local pipeline")
	for rid in [pipeline, fb, target, shader]:
		if rid.is_valid():
			rd.free_rid(rid)

func finish_local_maps() -> void:
	if local_rd == null:
		return
	for frame in range(60):
		await process_frame
		RenderingServer.call_on_render_thread(measure_live_maps)
		if frame >= 8 and live_count == 2:
			break
	require(maps_released and live_count == 2 and local_maps.size() == 2, "shared owner release")
	print("XR_DUAL_RETIRED released=", maps_released, " live=", live_count)
	for index in local_maps.size():
		var rid := local_maps[index]
		draw_local_map(rid, index)
		local_rd.free_rid(rid)
		require(not local_rd.texture_is_valid(rid), "local release")
	local_maps.clear()
	var id := local_rd.get_instance_id()
	local_rd.free()
	require(not is_instance_id_valid(id), "local device release")
	live_count = -1

func exercise_renderer(adapter: XRInterfaceExtension, rd: RenderingDevice) -> void:
	var separate := "--separate" in OS.get_cmdline_user_args()
	var main_thread := OS.get_thread_caller_id()
	RenderingServer.call_on_render_thread(allocate_maps.bind(rd))
	RenderingServer.force_sync()
	require(allocation_thread > 0 and (allocation_thread != main_thread) == separate, "allocation thread")
	if not uniform.is_valid() or not variable.is_valid():
		require(false, "native import returned invalid RID")
	else:
		viewport = make_viewport(false)
		viewport.vrs_mode = Viewport.VRS_DISABLED
		adapter.call("configure_rate_map", XRInterface.XR_VRS_TEXTURE_FORMAT_RASTERIZATION_RATE_MAP, uniform)
		var baseline := await capture("disabled")
		check_callback(adapter, false)
		require(adapter.call("format_calls") == 0 and adapter.call("texture_calls") == 0, "disabled dispatch")

		viewport.vrs_mode = Viewport.VRS_XR
		adapter.call("configure_rate_map", XRInterface.XR_VRS_TEXTURE_FORMAT_FRAGMENT_DENSITY_MAP, variable)
		var declined := await capture("wrong-format")
		check_callback(adapter, true)
		require(adapter.call("format_calls") > 0 and adapter.call("texture_calls") == 0, "wrong format dispatch")
		require(declined == baseline, "wrong format changed pixels")
		withdraw_declined(adapter, rd, separate, "rejected")

		adapter.call("configure_rate_map", XRInterface.XR_VRS_TEXTURE_FORMAT_RASTERIZATION_RATE_MAP, uniform)
		var full_rate := await capture("full-rate")
		check_callback(adapter, true)
		require(adapter.call("format_calls") > 0 and adapter.call("texture_calls") > 0, "full rate callback")
		require(full_rate == baseline, "full density map changed pixels")

		adapter.call("configure_rate_map", XRInterface.XR_VRS_TEXTURE_FORMAT_RASTERIZATION_RATE_MAP, variable)
		var half_rate := await capture("half-rate")
		check_callback(adapter, true)
		require(adapter.call("format_calls") > 0 and adapter.call("texture_calls") > 0, "variable rate callback")
		require(half_rate != baseline, "variable rate map did not affect pixels")

		# While the device is reading a valid format, a second thread replaces
		# the offer with an incompatible one. Only the next query may see it.
		# Both native maps remain alive until the viewport has been detached.
		adapter.call("configure_rate_map", XRInterface.XR_VRS_TEXTURE_FORMAT_RASTERIZATION_RATE_MAP, variable)
		adapter.call("publish_on_query", XRInterface.XR_VRS_TEXTURE_FORMAT_FRAGMENT_DENSITY_MAP, uniform)
		var after := await capture("after-publication")
		var paired: int = adapter.call("paired_handoffs")
		var independent: bool = adapter.call("reader_checked") == 1
		require(independent, "shared reader slot")
		print("XR_VRS_READERS isolated=", independent, " handoffs=", paired)
		var cancelled: bool = adapter.call("worker_cancelled") == 1
		require(cancelled, "worker exited with query")
		print("XR_VRS_WORKER_CANCEL completed=", cancelled)
		var declined_calls: int = adapter.call("texture_calls")
		var queried: bool = adapter.call("format_calls") > 0 and adapter.call("callback_thread") == allocation_thread
		require(paired == 1 and declined_calls == 0 and queried and after == baseline, "torn rate map publication")
		print("XR_VRS_PUBLICATION paired=", paired, " declined_calls=", declined_calls,
			" queried=", queried, " fallback=", after == baseline)
		withdraw_declined(adapter, rd, separate, "published")
		adapter.call("configure_rate_map", XRInterface.XR_VRS_TEXTURE_FORMAT_RASTERIZATION_RATE_MAP, variable)
		var recovered := await capture("recovered")
		require(recovered == half_rate and adapter.call("texture_calls") > 0, "stale rate map after refusal")
		await exercise_msaa(adapter, baseline, half_rate)
		await rotate_maps(adapter, rd, baseline, half_rate)
		acquire_local_maps(rd)

		adapter.call("configure_rate_map", XRInterface.XR_VRS_TEXTURE_FORMAT_RASTERIZATION_RATE_MAP, RID())
		var invalid := await capture("empty")
		check_callback(adapter, true)
		require(adapter.call("format_calls") > 0 and adapter.call("texture_calls") > 0, "empty RID callback")
		require(invalid == baseline, "empty RID changed pixels")

		XRServer.primary_interface = null
		adapter.call("configure_rate_map", XRInterface.XR_VRS_TEXTURE_FORMAT_RASTERIZATION_RATE_MAP, variable)
		var detached := await capture("no-primary")
		check_callback(adapter, false)
		require(adapter.call("format_calls") == 0 and adapter.call("texture_calls") == 0, "detached dispatch")
		require(detached == baseline, "detached interface changed pixels")
		require(adapter.call("pending_rate_map_queries") == 0, "reader retained after detach")
		adapter.call("configure_rate_map", XRInterface.XR_VRS_TEXTURE_FORMAT_UNIFIED, RID())
		viewport.render_target_update_mode = SubViewport.UPDATE_DISABLED
		viewport.get_parent().free()
		viewport = null
		await process_frame
		await RenderingServer.frame_post_draw
	RenderingServer.call_on_render_thread(release_maps.bind(rd))
	RenderingServer.force_sync()
	await finish_local_maps()
	for frame in range(60):
		await process_frame
		RenderingServer.call_on_render_thread(measure_live_maps)
		if live_count == 0:
			break
	print("XR_VRS_LIVE remaining=", live_count)
	require(live_count == 0, "native maps retained")
	require(maps_released and cleanup_thread == allocation_thread and callback_checks == 6, "rate map cleanup")
	print("XR_VRS_THREADS main=", main_thread, " allocate=", allocation_thread, " checks=", callback_checks,
		" release=", cleanup_thread, " separate=", separate, " passed=", not failed)
	print("XR_VRS_RENDER actual_map=", not failed)

func import_map(rd: RenderingDevice, device: int, density: int) -> RID:
	if device == 0 or not ClassDB.class_exists(&"XrRateMapFixture"):
		return RID()
	var native: int = ClassDB.class_call_static(&"XrRateMapFixture", &"replace_map", device, SIZE.x, SIZE.y, density)
	if native == 0:
		return RID()
	geometry[density] = ClassDB.class_call_static(&"XrRateMapFixture", &"map_geometry")
	var handle := rd.texture_create_from_extension(RenderingDevice.TEXTURE_TYPE_2D,
		RenderingDevice.DATA_FORMAT_R8_UINT, RenderingDevice.TEXTURE_SAMPLES_1, RATE_MAP_ATTACHMENT,
		native, SIZE.x, SIZE.y, 1, 1, 1)
	# The Metal driver retains the imported map. Drop the fixture's strong reference.
	ClassDB.class_call_static(&"XrRateMapFixture", &"replace_map", 0, 0, 0, 0)
	return handle

func make_viewport(secondary: bool) -> SubViewport:
	var view := SubViewport.new()
	view.size = SIZE
	view.own_world_3d = true
	view.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	var display := TextureRect.new()
	display.texture = view.get_texture()
	root.add_child(display)
	display.add_child(view)
	var camera := Camera3D.new()
	camera.projection = Camera3D.PROJECTION_ORTHOGONAL
	camera.size = 2.0
	camera.position.z = 5.0
	camera.environment = Environment.new()
	camera.environment.background_mode = Environment.BG_COLOR
	camera.environment.background_color = Color.BLACK
	view.add_child(camera)
	camera.make_current()
	var plane := MeshInstance3D.new()
	var quad := QuadMesh.new()
	quad.size = Vector2(2.9, 1.5)
	plane.mesh = quad
	var stripes := Shader.new()
	stripes.code = """shader_type spatial;
render_mode unshaded;
void fragment() {
	ALBEDO = fract(UV.x * 13.0) < 0.5 ? vec3(1.0, 0.0, 0.0) : vec3(0.0, 1.0, 0.0);
}"""
	if secondary:
		stripes.code = stripes.code.replace("vec3(1.0, 0.0, 0.0)", "vec3(0.0, 0.0, 1.0)")
	var paint := ShaderMaterial.new()
	paint.shader = stripes
	plane.material_override = paint
	view.add_child(plane)
	return view

func capture(step: String) -> String:
	for frame in range(6):
		await process_frame
		await RenderingServer.frame_post_draw
	# Drain the preceding draw before reading callbacks or publishing the next offer.
	RenderingServer.force_sync()
	return read_frame(viewport, step)

func read_frame(view: SubViewport, step: String) -> String:
	var image := view.get_texture().get_image()
	if not _frame_fits(image):
		require(false, "missing frame " + step)
		return ""
	return save_frame(image, step)

func save_frame(image: Image, step: String) -> String:
	image.convert(Image.FORMAT_RGBA8)
	var path := OS.get_environment("GODOT_KOTLIN_SHOT_DIR").path_join(step + ".png")
	require(image.save_png(path) == OK, "save " + step)
	if step == "disabled":
		require(image.get_pixel(0, 0) == Color.BLACK and image.get_pixel(160, 90) != Color.BLACK,
			"reference frame geometry")
	var digest := digest_frame(image)
	print("XR_MSAA_FRAME step=" if step.begins_with("msaa-") else "XR_VRS_FRAME step=", step, " captured=true sha256=", digest)
	return digest

func digest_frame(image: Image) -> String:
	var hash := HashingContext.new()
	hash.start(HashingContext.HASH_SHA256)
	hash.update(image.get_data())
	return hash.finish().hex_encode()


# Rebuild the color/depth and resolve attachments on a live viewport.
func exercise_msaa(adapter: XRInterfaceExtension, baseline: String, half_rate: String) -> void:
	var format := XRInterface.XR_VRS_TEXTURE_FORMAT_RASTERIZATION_RATE_MAP
	for level in [Viewport.MSAA_2X, Viewport.MSAA_4X, Viewport.MSAA_DISABLED]:
		var samples := 1 << int(level)
		var prefix := "msaa-" + str(samples) + "-"
		viewport.msaa_3d = level
		viewport.vrs_mode = Viewport.VRS_DISABLED
		adapter.call("configure_rate_map", format, uniform)
		var off := await capture(prefix + "off")
		require(adapter.call("format_calls") == 0 and adapter.call("texture_calls") == 0, prefix + "disabled")
		viewport.vrs_mode = Viewport.VRS_XR
		for stage in ["full", "half", "empty", "restored"]:
			var attachment := variable if stage == "half" else (RID() if stage == "empty" else uniform)
			adapter.call("configure_rate_map", format, attachment)
			var actual := await capture(prefix + stage)
			require(adapter.call("format_calls") > 0 and adapter.call("texture_calls") > 0
				and adapter.call("callback_thread") == allocation_thread, prefix + stage + " dispatch")
			require((actual != off) == (stage == "half"), prefix + stage + " resolve")
			if samples == 1:
				require(actual == (half_rate if stage == "half" else baseline), "MSAA disable recovery")
		print("XR_MSAA samples=", samples, " passed=", not failed)


static func _frame_fits(image: Image) -> bool:
	return image != null and not image.is_empty() and image.get_size() == SIZE
