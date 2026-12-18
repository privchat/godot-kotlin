extends SceneTree

func _initialize() -> void:
	_run.call_deferred()

static func _format(width: int, height: int, levels: int) -> RDTextureFormat:
	var fmt := RDTextureFormat.new()
	fmt.width = width
	fmt.height = height
	fmt.mipmaps = levels
	fmt.format = RenderingDevice.DATA_FORMAT_R8G8B8A8_UNORM
	fmt.usage_bits = RenderingDevice.TEXTURE_USAGE_CAN_COPY_FROM_BIT | RenderingDevice.TEXTURE_USAGE_CAN_UPDATE_BIT
	return fmt

func _run() -> void:
	run_pairs(root)
	if "--pairs-only" in OS.get_cmdline_user_args():
		quit()
		return
	var passed: bool = load("res://mips.gd").new().run(root, "res://scripts/kotlin_texture_mip_readback.kt", true)
	quit(0 if passed else 1)

static func run_pairs(parent: Window) -> void:
	var host: Node = load("res://scripts/kotlin_texture_mip_readback.kt").new()
	parent.add_child(host)
	for i in 8:
		var previous := PackedByteArray()
		previous.resize(176304)
		previous.fill(61 + i)
		var wanted := previous.duplicate()
		wanted.fill(37)
		wanted.encode_u32(176300, 0x11223344 + i)
		if i % 2 == 0:
			previous.encode_u32(176300, wanted.decode_u32(176300))
		var result = host.call("tail_pair", _format(3673, 12, 1), _format(257, 129, 9), RDTextureView.new(), previous, wanted)
		print("PAIR ", i, " ", result)
		if i == 7:
			print("REUSE ", host.call("reuse_pair", _format(3673, 12, 1), _format(257, 129, 9), RDTextureView.new(), previous, wanted))
	host.free()
