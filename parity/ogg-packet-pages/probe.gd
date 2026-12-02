extends SceneTree

const SOURCE := "res://scripts/kotlin_ogg_packet_pages.kt"
const SAMPLE := "res://two-tone.ogg"
const TITLE := "Synthetic packet-page fixture"


func _initialize() -> void:
	_probe.call_deferred()


func _pages(rows: Array) -> Array:
	var result: Array[Array] = []
	for page in rows:
		result.append(Array(page, TYPE_PACKED_BYTE_ARRAY, "", null))
	return result


func _same(actual: Variant, expected: Array) -> bool:
	if not actual is Array or actual.get_typed_builtin() != TYPE_ARRAY or actual.size() != expected.size():
		return false
	for index in actual.size():
		var row: Variant = actual[index]
		if not row is Array or row.get_typed_builtin() != TYPE_PACKED_BYTE_ARRAY or row != expected[index]:
			return false
	return true


func _import(config: Resource) -> Dictionary:
	var stream := AudioStreamOggVorbis.load_from_buffer(FileAccess.get_file_as_bytes(SAMPLE))
	if stream == null or stream.packet_sequence == null:
		return {}
	var seq := stream.packet_sequence
	var expected := _pages(seq.packet_data)
	var positions: Array[int] = []
	for position in seq.granule_positions:
		positions.append(position)
	var valid: bool = seq.packet_data.get_typed_builtin() == TYPE_ARRAY and seq.packet_data.size() >= 3 \
		and seq.packet_data[0].get_typed_builtin() == TYPE_NIL and stream.tags.get("title") == TITLE \
		and seq.sampling_rate == 16000.0 and seq.get_length() == 2.0
	var imported: bool = config.call("import_stream", stream) == true
	return {"pages": expected, "positions": positions, "valid": valid and imported,
		"source": weakref(stream), "sequence": weakref(seq)}


func _collect() -> void:
	var path := "res://scripts/BuildProfileLifetime.cs"
	if ResourceLoader.exists(path):
		var helper := Node.new()
		helper.set_script(load(path))
		for _frame in 3:
			helper.call("CollectWrappers")
			await process_frame
		helper.free()
	await process_frame


func _freed(refs: Array) -> bool:
	for _attempt in 8:
		await _collect()
		if refs.all(func(ref: WeakRef): return ref.get_ref() == null):
			return true
		await create_timer(0.025).timeout
	return false


func _play(config: Resource, expected: Dictionary) -> Array:
	var player := AudioStreamPlayer.new()
	root.add_child(player)
	var attached: bool = config.call("attach_stream", player) == true
	var stream := player.stream as AudioStreamOggVorbis
	var valid := attached and stream != null and stream.packet_sequence != null
	if not valid:
		player.free()
		return [false, false, false, []]
	var sequence := stream.packet_sequence
	var ordered: bool = sequence.packet_data == expected.pages and sequence.packet_data.get_typed_builtin() == TYPE_ARRAY \
		and sequence.granule_positions == PackedInt64Array(expected.positions) and sequence.sampling_rate == 16000.0 \
		and stream.tags.get("title") == TITLE and is_equal_approx(stream.get_length(), 2.0)
	player.play()
	await create_timer(0.04).timeout
	var playing := player.playing
	player.seek(0.70)
	await create_timer(0.06).timeout
	var seeked := player.playing and player.get_playback_position() >= 0.65
	player.stop()
	player.stream = null
	var refs := [weakref(stream), weakref(sequence), weakref(player)]
	player.free()
	print("OGG_PACKET_PAGES_PLAYBACK ordered=", ordered, " playing=", playing, " seeked=", seeked)
	return [ordered, playing, seeked, refs]


func _persist(config: Resource, suffix: String, expected: Dictionary) -> bool:
	var path := "res://packet-pages-%d.%s" % [OS.get_process_id(), suffix]
	if ResourceSaver.save(config, path) != OK:
		return false
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	if DirAccess.remove_absolute(path) != OK or loaded == null:
		return false
	if expected.is_empty():
		return _same(loaded.get(&"pages"), [])
	if not _same(loaded.get(&"pages"), expected.pages) or loaded.get(&"granules") != expected.positions \
			or loaded.get(&"sample_rate") != 16000.0:
		return false
	var playback := await _play(loaded, expected)
	return playback[0] and playback[1] and playback[2] and (await _freed(playback[3]))


func _rejects_call(config: Resource, input: Variant) -> bool:
	var expression := Expression.new()
	if expression.parse("replace_pages(input)", ["input"]) != OK:
		return false
	expression.execute([input], config, false)
	return expression.has_execute_failed()


func _reject(config: Resource, expected: Array) -> bool:
	var oversized_page: Array = []
	oversized_page.resize(257)
	oversized_page.fill(PackedByteArray())
	var too_many_pages: Array = []
	too_many_pages.resize(257)
	too_many_pages.fill([])
	var large_page := oversized_page.slice(0, 256)
	var packet_limit: Array = []
	packet_limit.resize(17)
	packet_limit.fill(large_page)
	var packed_limit := PackedByteArray()
	packed_limit.resize(65536)
	var max_ok := _same(config.call("echo_pages", _pages([[packed_limit]])), [[packed_limit]])
	packed_limit.resize(65537)
	var invalid := [
		[expected[0], Array([], TYPE_PACKED_INT32_ARRAY, "", null)],
		[expected[0], [0]], [expected[0], null], Array([], TYPE_DICTIONARY, "", null),
		[oversized_page], too_many_pages, packet_limit, [[packed_limit]],
	]
	for input in invalid:
		config.set(&"pages", input)
		if not _same(config.get(&"pages"), expected) or not _rejects_call(config, input) \
				or not _same(config.get(&"pages"), expected):
			return false
	var probe := OggPacketSequence.new()
	var legacy: bool = config.call("test_legacy_methods", probe) == true
	var write_atomic: bool = config.call("test_rejected_write", probe) == true
	print("OGG_PACKET_PAGES_REFUSALS properties=", invalid.size(), " methods=", invalid.size(),
		" native_write_atomic=", write_atomic, " native_legacy=", legacy, " max_bytes=", max_ok)
	return legacy and write_atomic and max_ok


func _probe() -> void:
	var script := load(SOURCE) as Script
	var config := script.new() as Resource if script and script.can_instantiate() else null
	if config == null:
		print("OGG_PACKET_PAGES_RESULT failures=1")
		quit(1)
		return
	var defaults := _same(config.get(&"pages"), [])
	var expected := _import(config)
	if expected.is_empty() or not expected.valid:
		print("OGG_PACKET_PAGES_RESULT failures=1")
		quit(1)
		return
	var imported := _same(config.get(&"pages"), expected.pages)
	var source_freed := await _freed([expected.source, expected.sequence])
	var empty_page := _pages([expected.pages[0], []])
	var methods := _same(config.call("echo_pages", empty_page), empty_page) and _same(config.call("echo_pages", []), [])
	var input := _pages(expected.pages)
	config.call("replace_pages", input)
	input[0].clear()
	input.clear()
	var detached := _same(config.get(&"pages"), expected.pages)
	var copy: Array = config.get(&"pages")
	copy[0].clear()
	copy.clear()
	detached = _same(config.get(&"pages"), expected.pages) and detached
	var play := await _play(config, expected)
	var freed := await _freed(play[3])
	var text := await _persist(config, "tres", expected)
	var binary := await _persist(config, "res", expected)
	var strict := true
	if not OS.get_cmdline_user_args().has("--shared"):
		strict = _reject(config, expected.pages)
		print("OGG_PACKET_PAGES_KOTLIN malformed_atomic=", strict)
	config.set(&"pages", _pages([]))
	var cleared: bool = _same(config.get(&"pages"), []) and (await _persist(config, "res", {}))
	var weak: WeakRef = weakref(config)
	config = null
	var cleanup := freed and (await _freed([weak]))
	var passed: bool = defaults and imported and source_freed and methods and detached and play[0] and play[1] \
		and play[2] and text and binary and strict and cleared and cleanup
	print("OGG_PACKET_PAGES_SHARED defaults=", defaults, " imported=", imported, " source_freed=", source_freed,
		" methods=", methods, " detached=", detached, " ordered=", play[0], " played=", play[1], " seeked=", play[2],
		" text=", text, " binary=", binary, " cleared=", cleared, " cleanup=", cleanup)
	print("OGG_PACKET_PAGES_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
