extends RefCounted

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


func _mip_payload(size: Vector3i, levels: int, compressed: bool, seed: int) -> PackedByteArray:
	var data := PackedByteArray()
	for level in levels:
		var block_width := 4 if compressed else 1
		var bytes_per_block := 16 if compressed else 4
		var blocks := Vector2i((size.x + block_width - 1) / block_width, (size.y + block_width - 1) / block_width)
		var count := blocks.x * blocks.y * size.z * bytes_per_block
		var offset := data.size()
		data.resize(offset + count)
		for index in count:
			data[offset + index] = (seed + 37 * level + 29 * index) & 255
		size = Vector3i(maxi(1, size.x >> 1), maxi(1, size.y >> 1), maxi(1, size.z >> 1))
	return data


func run(root: Window, fixture: String) -> bool:
	var script := load(fixture) as Script
	var host := script.new() as Node if script and script.can_instantiate() else null
	if not host:
		return false
	root.add_child(host)
	var host_id := host.get_instance_id()
	var expected_bug := "--expect-incorrect-mips" in OS.get_cmdline_user_args()
	var passed := true
	for row in CASES:
		var size: Vector3i = row[1]
		var layers: int = row[2]
		var levels: int = row[3]
		var bc3: bool = row[4]
		var format := RDTextureFormat.new()
		format.width = size.x
		format.height = size.y
		format.depth = size.z
		format.array_layers = layers
		format.mipmaps = levels
		format.texture_type = RenderingDevice.TEXTURE_TYPE_3D if size.z > 1 else (RenderingDevice.TEXTURE_TYPE_2D_ARRAY if layers > 1 else RenderingDevice.TEXTURE_TYPE_2D)
		format.format = RenderingDevice.DATA_FORMAT_BC3_UNORM_BLOCK if bc3 else RenderingDevice.DATA_FORMAT_R8G8B8A8_UNORM
		format.usage_bits = RenderingDevice.TEXTURE_USAGE_CAN_COPY_FROM_BIT | RenderingDevice.TEXTURE_USAGE_CAN_UPDATE_BIT
		var initial := _mip_payload(size, levels, bc3, 17)
		var second := _mip_payload(size, levels, bc3, 101) if layers == 2 else PackedByteArray()
		var updated := _mip_payload(size, levels, bc3, 193)
		var status: String = host.call("texture_round", format, RDTextureView.new(), initial, second, updated)
		print("TEXTURE_MIPS ", row[0], " ", status)
		var async_good: bool = not expected_bug or (size.x >> (levels - 1) > 0 and size.y >> (levels - 1) > 0)
		var expected := "bytes=%d sync=true async=%s updated_sync=true updated_async=%s snapshots=true uint_refused=true rid_freed=true device_closed=true" % [
			initial.size(), str(async_good), str(async_good),
		]
		passed = passed and status == expected
	host.free()
	passed = passed and not is_instance_id_valid(host_id)
	print("TEXTURE_MIPS_RESULT passed=", passed, " expected_bug=", expected_bug)
	return passed
