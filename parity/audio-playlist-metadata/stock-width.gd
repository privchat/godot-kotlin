extends SceneTree


class Metered extends AudioStream:
	var beats := 0

	func _get_bpm() -> float:
		return 120.0

	func _get_beat_count() -> int:
		return beats

	func _get_length() -> float:
		return 2.5


func _initialize() -> void:
	_probe.call_deferred()


func _probe() -> void:
	var metered := Metered.new()
	var playlist := AudioStreamPlaylist.new()
	playlist.stream_count = 1
	playlist.set_list_stream(0, metered)
	metered.beats = 4294967304
	var high := playlist.get_length()
	metered.beats = -4294967288
	var low := playlist.get_length()
	playlist.set_list_stream(0, null)
	print("AUDIO_PLAYLIST_STOCK_WIDTH positive=", high, " negative=", low)
	quit(0 if high == 4.0 and low == 4.0 else 1)
