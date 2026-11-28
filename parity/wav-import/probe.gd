extends SceneTree

const SOURCE_FRAMES := 4096

func _initialize() -> void:
	_probe.call_deferred()

func _probe() -> void:
	var script := load("res://scripts/kotlin_wav_import.kt") as Script
	var fixture := script.new() as Resource if script and script.can_instantiate() else null
	if fixture == null:
		print("WAV_IMPORT_RESULT failures=1")
		quit(1)
		return
	var data := _make_wav()
	var input_path := "user://typed-wav-%d.wav" % OS.get_process_id()
	var file := FileAccess.open(input_path, FileAccess.WRITE)
	if file == null:
		print("WAV_IMPORT_RESULT failures=1")
		quit(1)
		return
	file.store_buffer(data)
	file.close()
	var pcm := fixture.call("import_buffer", data) as AudioStreamWAV
	var disk := fixture.call("import_file", input_path) as AudioStreamWAV
	var trim := fixture.call("import_trimmed", data) as AudioStreamWAV
	var ima := fixture.call("import_encoded", data, false) as AudioStreamWAV
	var qoa := fixture.call("import_encoded", data, true) as AudioStreamWAV
	var converted := _edited(pcm)
	var file_same := _edited(disk) and converted and disk.data == pcm.data
	var trimmed := trim != null and trim.stereo and trim.get_length() > 0.0 \
		and trim.get_length() < float(SOURCE_FRAMES) / 48000.0 and trim.loop_mode == AudioStreamWAV.LOOP_DISABLED
	var codecs := ima != null and qoa != null and ima.format == AudioStreamWAV.FORMAT_IMA_ADPCM \
		and qoa.format == AudioStreamWAV.FORMAT_QOA and not ima.stereo and not qoa.stereo \
		and not ima.data.is_empty() and not qoa.data.is_empty() and absf(qoa.get_length() - SOURCE_FRAMES / 48000.0) < 0.001
	var refused: bool = fixture.call("import_invalid_rate", "user://wav-control-missing") == null \
		and fixture.call("import_invalid_region", data, true) == null \
		and fixture.call("import_invalid_region", data, false) == null
	var text := _round_trip(pcm, "tres")
	var binary := _round_trip(pcm, "res")
	var deleted := DirAccess.remove_absolute(input_path) == OK
	fixture = null
	data.fill(0)
	var detached := _edited(pcm)
	var pcm_life: WeakRef = weakref(pcm)
	pcm = null
	disk = null
	trim = null
	ima = null
	qoa = null
	if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
		var gc := Node.new()
		gc.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _frame in range(3):
			gc.call("CollectWrappers")
			await process_frame
		gc.free()
	await process_frame
	var released: bool = pcm_life.get_ref() == null
	print("WAV_IMPORT_SHARED converted=", converted, " file=", file_same, " trim=", trimmed, " codecs=", codecs,
		" refused=", refused, " text=", text, " binary=", binary, " detached=", detached, " released=", released, " cleaned=", deleted)
	var passed := converted and file_same and trimmed and codecs and refused and text and binary and detached and released and deleted
	print("WAV_IMPORT_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)

func _edited(stream: AudioStreamWAV) -> bool:
	return stream != null and stream.mix_rate == 24000 and not stream.stereo and stream.format == AudioStreamWAV.FORMAT_8_BITS \
		and stream.loop_mode == AudioStreamWAV.LOOP_FORWARD and stream.loop_begin == 64 and stream.loop_end == 1024 \
		and stream.data.size() == SOURCE_FRAMES / 2 and stream.data.has(127)

func _round_trip(stream: AudioStreamWAV, extension: String) -> bool:
	if stream == null:
		return false
	var path := "user://typed-wav-resource-%d.%s" % [OS.get_process_id(), extension]
	if ResourceSaver.save(stream, path) != OK:
		return false
	var restored := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) as AudioStreamWAV
	var removed := DirAccess.remove_absolute(path) == OK
	return removed and _edited(restored) and restored.data == stream.data

func _make_wav() -> PackedByteArray:
	var bytes := PackedByteArray()
	bytes.resize(44 + SOURCE_FRAMES * 4)
	bytes.encode_u32(0, 0x46464952) # RIFF
	bytes.encode_u32(4, bytes.size() - 8)
	bytes.encode_u32(8, 0x45564157) # WAVE
	bytes.encode_u32(12, 0x20746d66) # fmt
	bytes.encode_u32(16, 16)
	bytes.encode_u16(20, 1)
	bytes.encode_u16(22, 2)
	bytes.encode_u32(24, 48000)
	bytes.encode_u32(28, 192000)
	bytes.encode_u16(32, 4)
	bytes.encode_u16(34, 16)
	bytes.encode_u32(36, 0x61746164) # data
	bytes.encode_u32(40, SOURCE_FRAMES * 4)
	for frame in range(256, SOURCE_FRAMES - 256):
		var sample := 6000 if frame % 32 < 16 else 0x10000 - 6000
		bytes.encode_u16(44 + frame * 4, sample)
		bytes.encode_u16(46 + frame * 4, sample)
	return bytes
