extends RefCounted

# Both language hosts own their local devices. Each draw uses only that
# device's resources. Do not compare RID numbers across ownership domains.
const VERTEX := """
#version 450
void main() {
    vec2 p = vec2((gl_VertexIndex << 1) & 2, gl_VertexIndex & 2);
    gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0);
}
"""
const FRAGMENT := """
#version 450
layout(location=0) out vec4 color;
layout(push_constant, std430) uniform Params { vec4 tint; } params;
void main() {
    color = gl_FragCoord.x < 17.0 ? params.tint : vec4(0.0, 0.0, 1.0, 1.0);
}
"""

class Target:
	var host: Node
	var rd: RenderingDevice
	var texture: RID
	var framebuffer: RID
	var imported: RID
	var shader: RID
	var pipeline: RID
	var width: int
	var expected := PackedByteArray()
	var pending := false
	var readback := PackedByteArray()
	var snapshots: Array[PackedByteArray] = []

	func snapshot() -> bool:
		var count := snapshots.size()
		var receive := func(data: PackedByteArray): snapshots.append(data)
		if rd.texture_get_data_async(texture, 0, receive) != OK or snapshots.size() != count:
			return false
		rd.submit()
		rd.sync()
		if snapshots.size() != count + 1 or host.call("capture_texture", RID()):
			return false
		if not host.call("capture_texture", texture):
			return false
		var premature: PackedByteArray = host.call("take_texture_snapshot")
		return premature.is_empty()

	func open(root: Window, script: Script, size: int, height := 31, fragment := FRAGMENT) -> bool:
		width = size
		host = script.new()
		root.add_child(host)
		rd = host.call("create_device")
		if rd == null:
			return false
		var source := RDShaderSource.new()
		source.source_vertex = VERTEX
		source.source_fragment = fragment
		var code := rd.shader_compile_spirv_from_source(source, false)
		if code == null or code.compile_error_vertex != "" or code.compile_error_fragment != "":
			return false
		shader = rd.shader_create_from_spirv(code)
		if not shader.is_valid():
			return false
		var format := RDTextureFormat.new()
		format.width = width
		format.height = height
		format.format = RenderingDevice.DATA_FORMAT_R8G8B8A8_UNORM
		format.usage_bits = RenderingDevice.TEXTURE_USAGE_COLOR_ATTACHMENT_BIT | RenderingDevice.TEXTURE_USAGE_CAN_COPY_FROM_BIT
		texture = rd.texture_create(format, RDTextureView.new())
		if not texture.is_valid():
			return false
		framebuffer = rd.framebuffer_create([texture])
		if not framebuffer.is_valid():
			return false
		var blend := RDPipelineColorBlendState.new()
		blend.attachments = [RDPipelineColorBlendStateAttachment.new()]
		pipeline = rd.render_pipeline_create(shader, rd.framebuffer_get_format(framebuffer),
			RenderingDevice.INVALID_FORMAT_ID, RenderingDevice.RENDER_PRIMITIVE_TRIANGLES,
			RDPipelineRasterizationState.new(), RDPipelineMultisampleState.new(),
			RDPipelineDepthStencilState.new(), blend)
		return pipeline.is_valid()

	func queue_id() -> int:
		return rd.get_driver_resource(RenderingDevice.DRIVER_RESOURCE_COMMAND_QUEUE, RID(), 0)

	# Metal retains a matching-format texture on import. Never pass a native
	# handle across physical devices or assume this contract on other backends.
	func retain_peer(producer: Target) -> bool:
		# A headless dummy compositor can host a real local Metal device.
		# Confirm both local backends before interpreting their native handles.
		if RenderingServer.get_current_rendering_driver_name() != "metal":
			if DisplayServer.get_name() != "headless" or OS.get_environment("GODOT_KOTLIN_HEADLESS_METAL") != "1":
				return false
			var backend := rd.get_device_pipeline_cache_uuid()
			if not backend.begins_with("metal-driver-") or producer.rd.get_device_pipeline_cache_uuid() != backend:
				return false
			print("LOCAL_BACKEND ", backend)
		var device := rd.get_driver_resource(RenderingDevice.DRIVER_RESOURCE_LOGICAL_DEVICE, RID(), 0)
		if device == 0 or producer.rd.get_driver_resource(RenderingDevice.DRIVER_RESOURCE_LOGICAL_DEVICE, RID(), 0) != device:
			return false
		var handle := producer.rd.get_driver_resource(RenderingDevice.DRIVER_RESOURCE_TEXTURE, producer.texture, 0)
		if handle == 0:
			return false
		imported = rd.texture_create_from_extension(RenderingDevice.TEXTURE_TYPE_2D,
			RenderingDevice.DATA_FORMAT_R8G8B8A8_UNORM, RenderingDevice.TEXTURE_SAMPLES_1,
			RenderingDevice.TEXTURE_USAGE_COLOR_ATTACHMENT_BIT | RenderingDevice.TEXTURE_USAGE_CAN_COPY_FROM_BIT,
			handle, producer.width, 31, 1, 1)
		return imported.is_valid() and rd.get_driver_resource(RenderingDevice.DRIVER_RESOURCE_TEXTURE, imported, 0) == handle

	# Vulkan local devices own separate VkImages. Transfer the actual producer
	# readback, never a foreign handle or the expected test pattern.
	func upload_peer(size: int, pixels: PackedByteArray) -> bool:
		if pending or pixels.size() != size * 31 * 4:
			return false
		var format := RDTextureFormat.new()
		format.width = size
		format.height = 31
		format.format = RenderingDevice.DATA_FORMAT_R8G8B8A8_UNORM
		format.usage_bits = RenderingDevice.TEXTURE_USAGE_COLOR_ATTACHMENT_BIT | RenderingDevice.TEXTURE_USAGE_CAN_COPY_FROM_BIT
		imported = rd.texture_create(format, RDTextureView.new(), [pixels])
		return imported.is_valid()

	func adopt(size: int, original: PackedByteArray) -> bool:
		if not imported.is_valid() or pending:
			return false
		var pixels := rd.texture_get_data(imported, 0)
		print("DRAW_IMPORT width=", size, " size=", pixels.size(), " hex_sha256=", pixels.hex_encode().sha256_text())
		if pixels != original:
			return false
		rd.free_rid(framebuffer)
		rd.free_rid(texture)
		texture = imported
		imported = RID()
		width = size
		framebuffer = rd.framebuffer_create([texture])
		return framebuffer.is_valid()

	func submit(tint: Color) -> void:
		var data := PackedFloat32Array([tint.r, tint.g, tint.b, tint.a]).to_byte_array()
		var draw := rd.draw_list_begin(framebuffer, RenderingDevice.DRAW_CLEAR_COLOR_0, [Color.BLACK])
		rd.draw_list_bind_render_pipeline(draw, pipeline)
		rd.draw_list_set_push_constant(draw, data, data.size())
		rd.draw_list_draw(draw, false, 1, 3)
		rd.draw_list_end()
		rd.submit()
		pending = true
		expected.clear()
		for y in 31:
			for x in width:
				var pixel := tint if x < 17 else Color.BLUE
				expected.append_array(PackedByteArray([pixel.r8, pixel.g8, pixel.b8, 255]))

	func read() -> bool:
		if not pending:
			return false
		rd.sync()
		pending = false
		var actual := rd.texture_get_data(texture, 0)
		readback = actual
		print("DRAW_BYTES width=", width, " size=", actual.size(), " hex_sha256=", actual.hex_encode().sha256_text())
		return actual == expected

	func verify_language_snapshots() -> bool:
		if snapshots.size() != 2 or host.call("capture_texture", RID()):
			return false
		for i in 2:
			var data: PackedByteArray = host.call("take_texture_snapshot")
			if data != snapshots[i]:
				return false
			print("LANGUAGE_SNAPSHOT index=", i, " width=", width, " hex_sha256=", data.hex_encode().sha256_text())
		var extra: PackedByteArray = host.call("take_texture_snapshot")
		return extra.is_empty()

	func close(check_snapshots := false) -> bool:
		var released := false
		if rd != null:
			if pending:
				rd.sync()
			for rid in [pipeline, framebuffer, texture, imported, shader]:
				if rid.is_valid():
					rd.free_rid(rid)
			var id := rd.get_instance_id()
			released = host.call("close_device") and not is_instance_id_valid(id) and not host.call("close_device")
		if check_snapshots:
			released = released and verify_language_snapshots()
		if host != null:
			host.free()
		return released and not is_instance_valid(host)


func run(root: Window, script: Script) -> bool:
	var shared := RenderingServer.get_rendering_device().get_instance_id()
	for first in 2:
		var pair := [Target.new(), Target.new()]
		var ok: bool = pair[0].open(root, script, 37) and pair[1].open(root, script, 59)
		if not ok:
			for target in pair:
				target.close()
			return false
		var a: Target = pair[first]
		var b: Target = pair[1 - first]
		var queue := b.queue_id()
		var distinct := a.rd != b.rd and queue != 0 and a.queue_id() != 0 and a.queue_id() != queue
		var staged := DisplayServer.get_name() == "headless" and OS.get_environment("GODOT_KOTLIN_HEADLESS_VULKAN") == "1"
		var retained := distinct and not staged and b.retain_peer(a)
		a.submit(Color.RED)
		b.submit(Color.GREEN)
		var one := a.read()
		var retired := a.close()
		var live := b.queue_id() == queue and b.pending
		var two := b.read()
		b.submit(Color.YELLOW)
		var three := b.read()
		# First access on the receiving queue follows the producer's sync and destruction.
		if staged and distinct and one and retired:
			retained = b.upload_peer(a.width, a.readback)
			print("LOCAL_BACKEND vulkan-staged uploaded=", retained)
		var adopted := retained and b.adopt(a.width, a.expected)
		var capture := OS.get_environment("GODOT_KOTLIN_QUEUE_SNAPSHOTS") == "1"
		if adopted and capture:
			adopted = b.snapshot()
		if adopted:
			b.submit(Color.MAGENTA)
			adopted = b.read()
			if capture:
				adopted = adopted and b.snapshot() and not b.host.call("capture_texture", b.texture)
		var closed := b.close(capture)
		if capture:
			# Both devices are gone. Compare both callbacks after the second draw and shutdown.
			adopted = adopted and b.snapshots.size() == 2 and b.snapshots[0] == a.expected and b.snapshots[1] == b.expected
			for i in b.snapshots.size():
				print("QUEUE_SNAPSHOT first=", first, " index=", i, " width=", a.width,
					" hex_sha256=", b.snapshots[i].hex_encode().sha256_text())
		var intact := shared == RenderingServer.get_rendering_device().get_instance_id()
		ok = distinct and one and retired and live and two and three and adopted and closed and intact
		print("DUAL_DRAW first=", first, " distinct=", distinct, " retired=", retired,
			" peer_pending=", live, " pixels=", one and two and three, " adopted=", adopted, " closed=", closed, " shared=", intact)
		if not ok:
			return false
	return true
