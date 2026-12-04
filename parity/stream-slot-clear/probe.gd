extends SceneTree

class LocalRelay:
	extends Node

	func set_slots(playlist: AudioStreamPlaylist, sync: AudioStreamSynchronized, index: int, stream: AudioStream) -> void:
		playlist.set_list_stream(index, stream)
		sync.set_sync_stream(index, stream)

func _initialize() -> void:
	call_deferred("_run")

func _wav(level: int, count: int) -> AudioStreamWAV:
	var data := PackedByteArray()
	data.resize(count)
	data.fill(level)
	var wav := AudioStreamWAV.new()
	wav.format = AudioStreamWAV.FORMAT_8_BITS
	wav.mix_rate = 22050
	wav.data = data
	return wav

func _peak(playback: AudioStreamPlayback) -> float:
	var mixed := playback.mix_audio(1.0, 128)
	var peak := 0.0
	for frame in mixed:
		peak = maxf(peak, absf(frame.x))
	return peak

func _run() -> void:
	var relay: Node
	if "--stock" in OS.get_cmdline_user_args():
		relay = LocalRelay.new()
	else:
		var script := load("res://scripts/kotlin_stream_slot_clear.kt")
		if script == null or not script.can_instantiate():
			quit(1)
			return
		relay = script.new()
	root.add_child(relay)
	var playlist := AudioStreamPlaylist.new()
	playlist.stream_count = 2
	playlist.loop = false
	playlist.shuffle = false
	var sync := AudioStreamSynchronized.new()
	sync.stream_count = 2
	sync.set_sync_stream_volume(1, -6.0)
	var loud := _wav(72, 4410)
	var quiet := _wav(24, 2205)
	var loud_id := loud.get_instance_id()
	relay.call("set_slots", playlist, sync, 0, loud)
	relay.call("set_slots", playlist, sync, 1, quiet)
	var playlist_player := playlist.instantiate_playback()
	var sync_player := sync.instantiate_playback()
	playlist_player.start()
	sync_player.start()
	var playlist_before := _peak(playlist_player)
	var sync_before := _peak(sync_player)
	var initial := playlist_player.is_playing() and sync_player.is_playing() \
		and playlist_before > 0.45 and sync_before > 0.50 \
		and is_equal_approx(playlist.get_length(), 0.30) and is_equal_approx(sync.get_length(), 0.20)

	var bounds := true
	if relay.has_method("reject_overwide"):
		var refused: bool = relay.call("reject_overwide", playlist, sync)
		var intact := playlist_player.is_playing() and sync_player.is_playing() \
			and playlist.get_list_stream(0) == loud and sync.get_sync_stream(0) == loud
		bounds = refused and intact
		print("STREAM_SLOT_CLEAR_NATIVE refused=", refused, " intact=", intact)
	relay.call("set_slots", playlist, sync, 0, null)
	var stopped := not playlist_player.is_playing() and not sync_player.is_playing()
	var cleared := playlist.get_list_stream(0) == null and sync.get_sync_stream(0) == null
	var preserved := playlist.stream_count == 2 and sync.stream_count == 2 and playlist.get_list_stream(1) == quiet \
		and sync.get_sync_stream(1) == quiet and is_equal_approx(sync.get_sync_stream_volume(1), -6.0)
	var resized := is_equal_approx(playlist.get_length(), 0.10) and is_equal_approx(sync.get_length(), 0.10)
	playlist_player.start()
	sync_player.start()
	var playlist_after := _peak(playlist_player)
	var sync_after := _peak(sync_player)
	var remixed := playlist_player.is_playing() and sync_player.is_playing() and playlist_after > 0.1 \
		and sync_after > 0.04 and playlist_after < playlist_before * 0.6 and sync_after < sync_before * 0.4
	var saved := _roundtrip(playlist, false) and _roundtrip(sync, true)
	loud = null
	if relay.has_method("settle_managed_references"):
		relay.call("settle_managed_references")
	var released := false
	for _frame in range(8):
		await process_frame
		if not is_instance_id_valid(loud_id):
			released = true
			break
	var live := playlist_player.is_playing() and sync_player.is_playing()
	playlist_player.stop()
	sync_player.stop()
	var failures := 0 if initial and stopped and cleared and preserved and resized and remixed and saved and released and live and bounds else 1
	print("STREAM_SLOT_PCM playlist_before=%.6f playlist_after=%.6f sync_before=%.6f sync_after=%.6f"
		% [playlist_before, playlist_after, sync_before, sync_after])
	print("STREAM_SLOT_CLEAR initial=", initial, " stopped=", stopped, " cleared=", cleared, " preserved=", preserved,
		" duration=", resized, " remixed=", remixed, " saved=", saved, " released=", released, " live=", live)
	print("STREAM_SLOT_CLEAR_RESULT failures=", failures)
	quit(failures)

func _roundtrip(source: AudioStream, sync: bool) -> bool:
	for extension in ["tres", "res"]:
		var path := "user://stream-slot-clear.%s" % extension
		if ResourceSaver.save(source, path) != OK:
			return false
		var copy := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
		DirAccess.remove_absolute(path)
		if sync:
			var synchronized := copy as AudioStreamSynchronized
			if synchronized == null or synchronized.stream_count != 2 or synchronized.get_sync_stream(0) != null \
					or synchronized.get_sync_stream(1) == null or not is_equal_approx(synchronized.get_sync_stream_volume(1), -6.0):
				return false
		else:
			var playlist := copy as AudioStreamPlaylist
			if playlist == null or playlist.stream_count != 2 or playlist.get_list_stream(0) != null \
					or playlist.get_list_stream(1) == null or not is_equal_approx(playlist.get_length(), 0.10):
				return false
	return true
