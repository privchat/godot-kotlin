extends SceneTree

# Leave the owner in the tree and the GPU submission unsynchronized.
# The harness checks the callback and close markers after this script quits.
func _initialize() -> void:
	_start.call_deferred()


func _start() -> void:
	run_pending(self, "res://scripts/ComputeReadbackReference.cs" if FileAccess.file_exists("res://scripts/ComputeReadbackReference.cs") else "res://scripts/kotlin_compute_readback.kt")


static func run_pending(tree: SceneTree, fixture: String) -> void:
	var host := load(fixture).new() as Node
	tree.root.add_child(host)
	var device := host.call("create_device") as RenderingDevice
	if device == null:
		tree.quit(1)
		return
	var format := RDTextureFormat.new()
	format.width = 2
	format.height = 1
	format.format = RenderingDevice.DATA_FORMAT_R8G8B8A8_UNORM
	format.usage_bits = RenderingDevice.TEXTURE_USAGE_CAN_COPY_FROM_BIT | RenderingDevice.TEXTURE_USAGE_SAMPLING_BIT
	var bytes := PackedByteArray([19, 7, 43, 255, 84, 63, 173, 255])
	if not host.call("begin_exit_read", format, RDTextureView.new(), bytes):
		tree.quit(1)
		return
	print("EXIT_PENDING submitted=true")
	tree.quit(0)
