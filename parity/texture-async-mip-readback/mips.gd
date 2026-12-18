extends RefCounted

const FORMATS := [
	["R8_UNORM", Vector3i(16, 4, 1), 2, 5, false, RenderingDevice.DATA_FORMAT_R8_UNORM, 1],
	["R8G8_UNORM", Vector3i(16, 4, 1), 2, 5, false, RenderingDevice.DATA_FORMAT_R8G8_UNORM, 2],
	["R8G8B8A8_SRGB", Vector3i(16, 4, 1), 2, 5, false, RenderingDevice.DATA_FORMAT_R8G8B8A8_SRGB, 4],
	["R16_SFLOAT", Vector3i(16, 4, 1), 2, 5, false, RenderingDevice.DATA_FORMAT_R16_SFLOAT, 2],
	["R16G16_SFLOAT", Vector3i(16, 4, 1), 2, 5, false, RenderingDevice.DATA_FORMAT_R16G16_SFLOAT, 4],
	["R16G16B16A16_SFLOAT", Vector3i(16, 4, 1), 2, 5, false, RenderingDevice.DATA_FORMAT_R16G16B16A16_SFLOAT, 8],
	["R32_SFLOAT", Vector3i(16, 4, 1), 2, 5, false, RenderingDevice.DATA_FORMAT_R32_SFLOAT, 4],
	["R32G32_SFLOAT", Vector3i(16, 4, 1), 2, 5, false, RenderingDevice.DATA_FORMAT_R32G32_SFLOAT, 8],
	["R32G32B32A32_SFLOAT", Vector3i(16, 4, 1), 2, 5, false, RenderingDevice.DATA_FORMAT_R32G32B32A32_SFLOAT, 16],
	["BC3_SRGB_BLOCK", Vector3i(16, 4, 1), 2, 5, true, RenderingDevice.DATA_FORMAT_BC3_SRGB_BLOCK, 16],
	["volume_R16_SFLOAT", Vector3i(13, 7, 5), 1, 4, false, RenderingDevice.DATA_FORMAT_R16_SFLOAT, 2],
	["volume_R16G16_SFLOAT", Vector3i(13, 7, 5), 1, 4, false, RenderingDevice.DATA_FORMAT_R16G16_SFLOAT, 4],
	["volume_R16G16B16A16_SFLOAT", Vector3i(13, 7, 5), 1, 4, false, RenderingDevice.DATA_FORMAT_R16G16B16A16_SFLOAT, 8],
	["volume_R32_SFLOAT", Vector3i(13, 7, 5), 1, 4, false, RenderingDevice.DATA_FORMAT_R32_SFLOAT, 4],
	["volume_R32G32_SFLOAT", Vector3i(13, 7, 5), 1, 4, false, RenderingDevice.DATA_FORMAT_R32G32_SFLOAT, 8],
	["volume_R32G32B32A32_SFLOAT", Vector3i(13, 7, 5), 1, 4, false, RenderingDevice.DATA_FORMAT_R32G32B32A32_SFLOAT, 16],
	["depth_line", Vector3i(1, 1, 17), 1, 5, false, RenderingDevice.DATA_FORMAT_R8G8B8A8_UNORM, 4],
	["depth_odd", Vector3i(3, 5, 33), 1, 6, false, RenderingDevice.DATA_FORMAT_R16G16B16A16_SFLOAT, 8],
	["depth_cube", Vector3i(8, 8, 8), 1, 4, false, RenderingDevice.DATA_FORMAT_R8G8B8A8_UNORM, 4],
	["BC1_RGB_UNORM_BLOCK", Vector3i(16, 4, 1), 2, 5, true, RenderingDevice.DATA_FORMAT_BC1_RGB_UNORM_BLOCK, 8],
	["BC1_RGB_SRGB_BLOCK", Vector3i(16, 4, 1), 2, 5, true, RenderingDevice.DATA_FORMAT_BC1_RGB_SRGB_BLOCK, 8],
	["BC1_RGBA_UNORM_BLOCK", Vector3i(16, 4, 1), 2, 5, true, RenderingDevice.DATA_FORMAT_BC1_RGBA_UNORM_BLOCK, 8],
	["BC1_RGBA_SRGB_BLOCK", Vector3i(16, 4, 1), 2, 5, true, RenderingDevice.DATA_FORMAT_BC1_RGBA_SRGB_BLOCK, 8],
	["BC2_UNORM_BLOCK", Vector3i(16, 4, 1), 2, 5, true, RenderingDevice.DATA_FORMAT_BC2_UNORM_BLOCK, 16],
	["BC2_SRGB_BLOCK", Vector3i(16, 4, 1), 2, 5, true, RenderingDevice.DATA_FORMAT_BC2_SRGB_BLOCK, 16],
	["BC4_UNORM_BLOCK", Vector3i(16, 4, 1), 2, 5, true, RenderingDevice.DATA_FORMAT_BC4_UNORM_BLOCK, 8],
	["BC4_SNORM_BLOCK", Vector3i(16, 4, 1), 2, 5, true, RenderingDevice.DATA_FORMAT_BC4_SNORM_BLOCK, 8],
	["BC5_UNORM_BLOCK", Vector3i(16, 4, 1), 2, 5, true, RenderingDevice.DATA_FORMAT_BC5_UNORM_BLOCK, 16],
	["BC5_SNORM_BLOCK", Vector3i(16, 4, 1), 2, 5, true, RenderingDevice.DATA_FORMAT_BC5_SNORM_BLOCK, 16],
	["BC6H_UFLOAT_BLOCK", Vector3i(16, 4, 1), 2, 5, true, RenderingDevice.DATA_FORMAT_BC6H_UFLOAT_BLOCK, 16],
	["BC6H_SFLOAT_BLOCK", Vector3i(16, 4, 1), 2, 5, true, RenderingDevice.DATA_FORMAT_BC6H_SFLOAT_BLOCK, 16],
	["BC7_UNORM_BLOCK", Vector3i(16, 4, 1), 2, 5, true, RenderingDevice.DATA_FORMAT_BC7_UNORM_BLOCK, 16],
	["BC7_SRGB_BLOCK", Vector3i(16, 4, 1), 2, 5, true, RenderingDevice.DATA_FORMAT_BC7_SRGB_BLOCK, 16],
]

const CASES := [
	["square", Vector3i(8, 8, 1), 2, 4, false],
	["wide", Vector3i(9, 5, 1), 2, 4, false],
	["tall", Vector3i(5, 9, 1), 2, 4, false],
	["thin", Vector3i(1, 9, 1), 2, 4, false],
	["volume", Vector3i(9, 5, 3), 1, 4, false],
	["multi_region", Vector3i(259, 7, 1), 2, 9, false],
	["bc3", Vector3i(16, 4, 1), 2, 5, true],
	["pixel", Vector3i(1, 1, 1), 1, 1, false],
	["row", Vector3i(17, 1, 1), 1, 5, false],
	["odd_square", Vector3i(31, 31, 1), 1, 5, false],
	["tiled", Vector3i(257, 256, 1), 1, 9, false],
	["bc3_column", Vector3i(4, 16, 1), 1, 5, true],
	["bc3_square", Vector3i(16, 16, 1), 1, 5, true],
]


func _mip_payload(size: Vector3i, levels: int, compressed: bool, seed: int, stride := 4) -> PackedByteArray:
	var data := PackedByteArray()
	for level in levels:
		var block_width := 4 if compressed else 1
		var bytes_per_block := stride
		var blocks := Vector2i((size.x + block_width - 1) / block_width, (size.y + block_width - 1) / block_width)
		var count := blocks.x * blocks.y * size.z * bytes_per_block
		var offset := data.size()
		data.resize(offset + count)
		for index in count:
			data[offset + index] = (seed + 37 * level + 29 * index) & 255
		size = Vector3i(maxi(1, size.x >> 1), maxi(1, size.y >> 1), maxi(1, size.z >> 1))
	return data


func integer_cases() -> Array:
	return channel_cases(false)


func channel_cases(normalized: bool) -> Array:
	var cases := []
	for bits in ([8, 16] if normalized else [8, 16, 32]):
		for channels in ["R", "RG", "RGBA"]:
			for sign in (["UNORM", "SNORM"] if normalized else ["UINT", "SINT"]):
				var name := ""
				for channel in channels:
					name += channel + str(bits)
				name += "_" + sign
				var key := "DATA_FORMAT_" + name
				if not ClassDB.class_has_integer_constant(&"RenderingDevice", key):
					push_error(key)
					return []
				var format := ClassDB.class_get_integer_constant(&"RenderingDevice", key)
				for shape: Vector3i in [Vector3i(17, 7, 1), Vector3i(3, 5, 17)]:
					var volume := shape.z > 1
					cases.append([name + ("_volume" if volume else "_array"), shape, 1 if volume else 2,
						5, false, format, channels.length() * bits / 8])
	return cases


func run_extended(root: Window, fixture: String) -> bool:
	var integers := integer_cases()
	var normalized := channel_cases(true)
	if integers.size() != 36 or normalized.size() != 24:
		return false
	return run(root, fixture, true, FORMATS + integers + normalized)


func run(root: Window, fixture: String, extended := false, custom: Array = []) -> bool:
	RenderingServer.call_on_render_thread(_record_render_thread.bind(OS.get_thread_caller_id()))
	var script := load(fixture) as Script
	var host := script.new() as Node if script and script.can_instantiate() else null
	if not host:
		return false
	root.add_child(host)
	var host_id := host.get_instance_id()
	var expected_bug := "--expect-incorrect-mips" in OS.get_cmdline_user_args()
	var passed := true
	if not extended:
		var formats := [["RGBA8", RenderingDevice.DATA_FORMAT_R8G8B8A8_UNORM, 4],
				["BC3_UNORM_BLOCK", RenderingDevice.DATA_FORMAT_BC3_UNORM_BLOCK, 16]]
		for row in FORMATS:
			if row[4]:
				formats.append([row[0], row[5], row[6]])
		for spec in formats:
			var compressed_cube: bool = spec[0] != "RGBA8"
			var side := 16 if compressed_cube else 8
			var levels := 5 if compressed_cube else 4
			var seed := _mip_payload(Vector3i(side, side, 1), levels, compressed_cube, 17, spec[2])
			for faces in [6, 12]:
				var cube := RDTextureFormat.new()
				cube.width = side
				cube.height = side
				cube.array_layers = faces
				cube.mipmaps = levels
				cube.texture_type = RenderingDevice.TEXTURE_TYPE_CUBE if faces == 6 else RenderingDevice.TEXTURE_TYPE_CUBE_ARRAY
				cube.format = spec[1]
				cube.usage_bits = RenderingDevice.TEXTURE_USAGE_CAN_COPY_FROM_BIT | RenderingDevice.TEXTURE_USAGE_CAN_UPDATE_BIT
				var ok: bool = host.call("cube_round", cube, RDTextureView.new(), seed)
				var label: String = "BC_CUBE " + spec[0] if compressed_cube else "CUBE_READBACK"
				print(label, " faces=", faces, " changed=", faces - 6, " bytes=", seed.size(), " passed=", ok)
				passed = passed and ok
	var cases := custom if not custom.is_empty() else (FORMATS if extended else CASES)
	for row in cases:
		var size: Vector3i = row[1]
		var layers: int = row[2]
		var levels: int = row[3]
		var compressed: bool = row[4]
		var format := RDTextureFormat.new()
		format.width = size.x
		format.height = size.y
		format.depth = size.z
		format.array_layers = layers
		format.mipmaps = levels
		format.texture_type = RenderingDevice.TEXTURE_TYPE_3D if size.z > 1 else (RenderingDevice.TEXTURE_TYPE_2D_ARRAY if layers > 1 else RenderingDevice.TEXTURE_TYPE_2D)
		format.format = RenderingDevice.DATA_FORMAT_BC3_UNORM_BLOCK if compressed else RenderingDevice.DATA_FORMAT_R8G8B8A8_UNORM
		var stride := 16 if compressed else 4
		if extended:
			format.format = row[5]
			stride = row[6]
		format.usage_bits = RenderingDevice.TEXTURE_USAGE_CAN_COPY_FROM_BIT | RenderingDevice.TEXTURE_USAGE_CAN_UPDATE_BIT
		var initial := _mip_payload(size, levels, compressed, 17, stride)
		var second := _mip_payload(size, levels, compressed, 101, stride) if layers == 2 else PackedByteArray()
		var updated := _mip_payload(size, levels, compressed, 193, stride)
		var status: String = host.call("texture_round", format, RDTextureView.new(), initial, second, updated)
		print("FORMAT_MIPS " if extended else "TEXTURE_MIPS ", row[0], " ", status)
		var async_good: bool = not expected_bug or (size.x >> (levels - 1) > 0 and size.y >> (levels - 1) > 0)
		var expected := "bytes=%d sync=true async=%s updated_sync=true updated_async=%s snapshots=true uint_refused=true rid_freed=true device_closed=true" % [
			initial.size(), str(async_good), str(async_good),
		]
		passed = passed and status == expected
	host.free()
	passed = passed and not is_instance_id_valid(host_id)
	print("FORMAT_RESULT passed=" if extended else "TEXTURE_MIPS_RESULT passed=", passed, " expected_bug=", expected_bug)
	return passed

static func _record_render_thread(caller: int) -> void:
	print("MIP_THREAD caller=", caller, " render=", OS.get_thread_caller_id())
