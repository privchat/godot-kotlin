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
	if "--check-device-unavailable" in OS.get_cmdline_user_args():
		var unavailable := device == null and RenderingServer.get_rendering_device() == null
		var rejected: bool = not host.call("close_device")
		host.free()
		print("LOCAL_DEVICE_NO_RENDERER unavailable=", unavailable, " close_refused=", rejected)
		quit(0 if unavailable and rejected else 1)
		return
	if device == null:
		host.free()
		print("COMPUTE_DEVICE unavailable")
		quit(1)
		return
	var device_id := device.get_instance_id()
	var shared := RenderingServer.get_rendering_device()
	var shared_id := shared.get_instance_id()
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
	if host.has_method("owner_thread_checks"):
		var ownership: String = host.call("owner_thread_checks")
		print("LOCAL_DEVICE_OWNERSHIP ", ownership)
		ok = ok and ownership == "wrong_thread=true worker_owned=true owner_live=true scope_released=true shared_live=true"
	var closed: bool = host.call("close_device")
	var repeat_refused: bool = not host.call("close_device")
	if host.has_method("externally_freed_device"):
		var external := host.call("externally_freed_device") as RenderingDevice
		var external_id := external.get_instance_id()
		external.free()
		var external_refused: bool = host.call("external_close_refused")
		external_refused = external_refused and not is_instance_id_valid(external_id)
		print("LOCAL_DEVICE_EXTERNAL freed=", external_refused)
		ok = ok and external_refused
	host.free()
	var released := not is_instance_id_valid(device_id) and not is_instance_id_valid(host_id)
	var shared_live := is_instance_id_valid(shared_id)
	print("COMPUTE_LIFETIME released=", released, " owner_closed=", closed,
		" repeat_refused=", repeat_refused, " shared_live=", shared_live)
	quit(0 if ok and empty and other_packed and unpacked and actual_bytes and released
		and closed and repeat_refused and shared_live else 1)
