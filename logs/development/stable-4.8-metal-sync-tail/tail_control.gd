extends SceneTree

const BYTES := 176304
var results: Array[PackedByteArray] = []


func _initialize() -> void:
	_run.call_deferred()


func _keep(bytes: PackedByteArray) -> void:
	results.append(bytes)


func _texture(rd: RenderingDevice, width: int, height: int, levels: int, data: PackedByteArray) -> RID:
	var fmt := RDTextureFormat.new()
	fmt.width = width
	fmt.height = height
	fmt.mipmaps = levels
	fmt.format = RenderingDevice.DATA_FORMAT_R8G8B8A8_UNORM
	fmt.usage_bits = RenderingDevice.TEXTURE_USAGE_CAN_COPY_FROM_BIT | RenderingDevice.TEXTURE_USAGE_CAN_UPDATE_BIT
	return rd.texture_create(fmt, RDTextureView.new(), [data])


func _run() -> void:
	var rd := RenderingServer.create_local_rendering_device()
	if rd == null:
		quit(2)
		return
	var probe := PackedByteArray()
	probe.resize(BYTES)
	probe.fill(37)
	# 3673 * 12 * 4 equals the entire 257 x 129 nine-level chain.
	var control := _texture(rd, 3673, 12, 1, probe)
	var target := _texture(rd, 257, 129, 9, probe)
	var ok := control.is_valid() and target.is_valid()
	if ok:
		ok = rd.texture_get_data(control, 0) == probe and rd.texture_get_data(target, 0) == probe
	print("SYNC initial=", ok)
	var original := "--expect-incorrect-mips" in OS.get_cmdline_user_args()
	for round_id in 8:
		if not ok:
			break
		var previous := probe.duplicate()
		previous.fill(61 + round_id)
		var wanted := probe.duplicate()
		wanted.encode_u32(BYTES - 4, 0x11223344 + round_id)
		var same := round_id % 2 == 0
		if same:
			previous.encode_u32(BYTES - 4, wanted.decode_u32(BYTES - 4))
		results.clear()
		ok = ok and rd.texture_update(control, 0, previous) == OK and rd.texture_update(target, 0, wanted) == OK
		ok = ok and rd.texture_get_data(control, 0) == previous and rd.texture_get_data(target, 0) == wanted
		if not ok:
			break
		ok = ok and rd.texture_get_data_async(control, 0, _keep) == OK and rd.texture_get_data_async(target, 0, _keep) == OK
		rd.submit()
		rd.sync()
		if not ok or results.size() != 2 or results[0] != previous or results[1].size() != BYTES:
			ok = false
			break
		var stable := rd.texture_get_data(control, 0) == previous and rd.texture_get_data(target, 0) == wanted
		print("SYNC round=", round_id, " updated=true stable=", stable)
		ok = ok and stable
		var prefix := results[1].slice(0, BYTES - 4) == wanted.slice(0, BYTES - 4)
		var correct := results[1] == wanted
		var prior := results[1].slice(BYTES - 4) == previous.slice(BYTES - 4)
		print("TAIL round=", round_id, " prefix=", prefix, " correct=", correct, " prior=", prior)
		ok = ok and prefix and correct == (same or not original) and prior == (same or original)
	rd.free_rid(target)
	rd.free_rid(control)
	rd.free()
	quit(0 if ok else 1)
