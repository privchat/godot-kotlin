extends SceneTree

const FIXTURE := "res://scripts/kotlin_compute_readback.kt"
const WORKGROUP := 32
const SHADER := """
#version 450
layout(local_size_x = 32) in;
layout(set = 0, binding = 0, std430) buffer Words {
    uint values[];
} output_buffer;
void main() {
    uint index = gl_GlobalInvocationID.x;
    output_buffer.values[index] = (output_buffer.values[index] ^ 0x807fff00u) + index;
}
"""


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var script := load(FIXTURE) as Script
	var host := script.new() as Node if script != null and script.can_instantiate() else null
	if host == null:
		quit(1)
		return
	root.add_child(host)
	var host_id := host.get_instance_id()
	var device := host.call("create_device") as RenderingDevice
	if device == null:
		host.free()
		print("COMPUTE_DEVICE unavailable")
		quit(1)
		return
	var device_id := device.get_instance_id()
	print("COMPUTE_DEVICE ", device.get_device_name())
	var ok := true
	for groups in [1, 64]:
		var source := RDShaderSource.new()
		source.source_compute = SHADER
		var input := PackedByteArray()
		var expected := PackedByteArray()
		input.resize(groups * WORKGROUP * 4)
		expected.resize(input.size())
		for index in groups * WORKGROUP:
			var value: int = (index * 0xbabecafe + 0x1378ff00) & 0xffffffff
			input.encode_u32(index * 4, value)
			expected.encode_u32(index * 4, ((value ^ 0x807fff00) + index) & 0xffffffff)
		var status: String = host.call("readback", device, source, RDUniform.new(), input, expected, groups)
		print("COMPUTE_READBACK groups=", groups, " bytes=", input.size(), " result=", status)
		ok = ok and status == "complete"

	var payload: Callable = host.call("byte_payload_probe")
	payload.call(PackedByteArray())
	var empty: bool = host.call("payload_result") == "empty"
	payload.call(PackedInt32Array([128]))
	var other_packed: bool = host.call("payload_result") == "rejected"
	payload.call([0, 128, 255])
	var unpacked: bool = host.call("payload_result") == "rejected"
	payload.call(PackedByteArray([0, 128, 255]))
	var actual_bytes: bool = host.call("payload_result") == "nonempty"
	payload = Callable()
	print("COMPUTE_PAYLOAD empty=", empty, " other_packed_rejected=", other_packed,
		" unpacked_rejected=", unpacked, " bytes=", actual_bytes)
	device.free()
	host.free()
	var released := not is_instance_id_valid(device_id) and not is_instance_id_valid(host_id)
	print("COMPUTE_LIFETIME released=", released)
	quit(0 if ok and empty and other_packed and unpacked and actual_bytes and released else 1)
