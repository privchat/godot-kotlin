extends Node

var failures := 0


func _ready() -> void:
	_exercise()
	print("AUDIO_STREAM_VIRTUALS_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "audio_stream_virtuals_probe", failures)


func _exercise() -> void:
	var stream_script := load("res://scripts/kotlin_probe_audio_stream.kt") as Script
	var playback_script := load("res://scripts/kotlin_probe_audio_playback.kt") as Script
	if stream_script == null or playback_script == null:
		_check(false, "Kotlin scripts loaded")
		return
	var stream := AudioStream.new()
	stream.set_script(stream_script)
	var fixture := AudioStreamPlayback.new()
	fixture.set_script(playback_script)
	if not stream.has_method(&"kotlin_set_playback") or not fixture.has_method(&"kotlin_call_counts"):
		_check(false, "Kotlin scripts attached to native resources")
		return

	_check(stream.get_length() == 12.5 and stream.is_monophonic(), "stream metadata through engine")
	var playback_id := fixture.get_instance_id()
	var weak: WeakRef = weakref(fixture)
	stream.call(&"kotlin_set_playback", playback_id)
	var playback := stream.instantiate_playback()
	_check(playback != null and playback.get_instance_id() == playback_id, "factory returned exact playback")
	fixture = null
	if playback != null:
		_check(weak.get_ref() != null, "factory answer retains playback")
		_check(not playback.is_playing() and playback.get_playback_position() == 0.0, "initial playback state")
		playback.start(1.25)
		_check(playback.is_playing() and playback.get_playback_position() == 1.25, "start forwards position")
		playback.seek(2.5)
		_check(playback.is_playing() and playback.get_playback_position() == 2.5, "seek forwards position")
		_check(playback.get_loop_count() == 3, "loop count through engine")
		playback.stop()
		_check(not playback.is_playing(), "stop forwarded")
		var counts := str(playback.call(&"kotlin_call_counts"))
		_check(counts == "starts=1 stops=1 seeks=1", "exact callbacks")
		print("AUDIO_STREAM_VIRTUALS_CALLBACKS ", counts)
	playback = null
	var released := weak.get_ref() == null
	# Managed wrappers may retain playback until GC.
	if playback_script.resource_path.get_extension() == "kt":
		_check(released, "playback released")
	print("AUDIO_STREAM_VIRTUALS_RELEASE immediate=", released)
	stream.call(&"kotlin_set_playback", 0)
	_check(stream.instantiate_playback() == null, "null factory answer")


func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("AUDIO_STREAM_VIRTUALS_FAIL ", detail)
