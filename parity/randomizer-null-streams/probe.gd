extends SceneTree

class LocalRelay:
	extends Node

	func insert_blank(randomizer: AudioStreamRandomizer) -> void:
		randomizer.add_stream(1, null, 0.5)

	func clear_stream(randomizer: AudioStreamRandomizer, index: int) -> void:
		randomizer.set_stream(index, null)

func _initialize() -> void:
	call_deferred("_run")

func _wave(samples: int) -> AudioStreamWAV:
	var pcm := PackedByteArray()
	pcm.resize(samples)
	pcm.fill(32)
	var wave := AudioStreamWAV.new()
	wave.format = AudioStreamWAV.FORMAT_8_BITS
	wave.mix_rate = 8000
	wave.data = pcm
	return wave

func _playlist_shape(randomizer: AudioStreamRandomizer, first: AudioStream, last: AudioStream) -> bool:
	return randomizer.streams_count == 4 and randomizer.get_stream(0) == first \
		and randomizer.get_stream(1) == null and randomizer.get_stream(2) == null \
		and randomizer.get_stream(3) == last \
		and randomizer.get_stream_probability_weight(0) == 1.0 \
		and randomizer.get_stream_probability_weight(1) == 0.5 \
		and randomizer.get_stream_probability_weight(2) == 4.0 \
		and randomizer.get_stream_probability_weight(3) == 2.0

func _sequence(randomizer: AudioStreamRandomizer) -> bool:
	var lengths: Array[float] = []
	var active := true
	for index in range(3):
		var playback := randomizer.instantiate_playback()
		if playback == null:
			return false
		playback.start()
		active = active and playback.is_playing()
		lengths.append(randomizer.get_length())
		playback.stop()
		active = active and not playback.is_playing()
		playback = null
	return active and is_equal_approx(lengths[0], 0.1) and is_equal_approx(lengths[1], 0.2) \
		and is_equal_approx(lengths[2], 0.1)

func _round_trip(randomizer: AudioStreamRandomizer, extension: String) -> bool:
	var path := "user://randomizer-null-streams" + extension
	var saved := ResourceSaver.save(randomizer, path) == OK
	var loaded := ResourceLoader.load(path, "AudioStreamRandomizer", ResourceLoader.CACHE_MODE_IGNORE) as AudioStreamRandomizer if saved else null
	var verified := loaded != null and loaded.streams_count == 4 \
		and loaded.get_stream(0) is AudioStreamWAV and loaded.get_stream(3) is AudioStreamWAV \
		and _playlist_shape(loaded, loaded.get_stream(0), loaded.get_stream(3)) and _sequence(loaded)
	loaded = null
	DirAccess.remove_absolute(path)
	return verified

func _settle(relay: Node) -> void:
	if relay.has_method("settle_managed_references"):
		relay.call("settle_managed_references")

func _run() -> void:
	var relay: Node
	if "--stock" in OS.get_cmdline_user_args():
		relay = LocalRelay.new()
	else:
		var script := load("res://scripts/kotlin_randomizer_null_streams.kt")
		if script == null or not script.can_instantiate():
			quit(1)
			return
		relay = script.new()
	root.add_child(relay)
	var randomizer := AudioStreamRandomizer.new()
	randomizer.playback_mode = AudioStreamRandomizer.PLAYBACK_SEQUENTIAL
	var first := _wave(800)
	var retired := _wave(2400)
	var last := _wave(1600)
	var ids := [randomizer.get_instance_id(), first.get_instance_id(), retired.get_instance_id(), last.get_instance_id()]
	randomizer.add_stream(0, first, 1.0)
	randomizer.add_stream(1, retired, 4.0)
	randomizer.add_stream(2, last, 2.0)
	var changes := [0]
	randomizer.changed.connect(func() -> void: changes[0] += 1)
	var refused := true
	if relay.has_method("reject_overwide"):
		refused = relay.call("reject_overwide", randomizer) and changes[0] == 0 \
			and randomizer.streams_count == 3 and randomizer.get_stream(1) == retired
		print("RANDOMIZER_NULL_STREAMS_NATIVE rejected=", refused)
	relay.call("insert_blank", randomizer)
	var inserted := randomizer.streams_count == 4 and randomizer.get_stream(1) == null \
		and randomizer.get_stream(2) == retired and randomizer.get_stream_probability_weight(1) == 0.5
	relay.call("clear_stream", randomizer, 2)
	var preserved := _playlist_shape(randomizer, first, last)
	var signaled: bool = changes[0] == 2
	retired = null
	_settle(relay)
	var retired_released := not is_instance_id_valid(ids[2])
	var playback := _sequence(randomizer)
	var text := _round_trip(randomizer, ".tres")
	var binary := _round_trip(randomizer, ".res")
	relay.call("clear_stream", randomizer, 0)
	relay.call("clear_stream", randomizer, 3)
	var empty_playback := randomizer.instantiate_playback()
	if empty_playback != null:
		empty_playback.start()
	var empty := randomizer.streams_count == 4 and empty_playback != null and not empty_playback.is_playing()
	empty_playback = null
	first = null
	last = null
	randomizer = null
	_settle(relay)
	var released := retired_released and ids.all(func(id: int) -> bool: return not is_instance_id_valid(id))
	relay.free()
	print("RANDOMIZER_NULL_STREAMS inserted=", inserted, " preserved=", preserved, " signaled=", signaled,
		" playback=", playback, " empty=", empty, " text=", text, " binary=", binary, " released=", released)
	var ok := refused and inserted and preserved and signaled and playback and empty and text and binary and released
	print("RANDOMIZER_NULL_STREAMS_RESULT failures=", 0 if ok else 1)
	quit(0 if ok else 1)
