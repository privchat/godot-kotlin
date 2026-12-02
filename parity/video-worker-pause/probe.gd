extends SceneTree


func _initialize() -> void:
	_verify.call_deferred()


func _wait_for_worker(playback: VideoStreamPlayback, method: StringName, prior: int) -> bool:
	for _i in range(180):
		if playback.call(method) > prior:
			return true
		await process_frame
	return false


func _release_managed() -> void:
	var helper_path := "res://scripts/BuildProfileLifetime.cs"
	if ResourceLoader.exists(helper_path):
		var helper := Node.new()
		helper.set_script(load(helper_path))
		for _i in range(3):
			helper.call("CollectWrappers")
			await process_frame
		helper.free()


func _verify() -> void:
	var loader := load("@PLAYBACK@") as Script
	var source := load("@STREAM@") as Script
	if loader == null or not loader.can_instantiate() or source == null or not source.can_instantiate():
		print("VIDEO_WORKER_PAUSE mounted=false")
		quit(1)
		return
	var playback := loader.new() as VideoStreamPlayback
	var stream := source.new() as VideoStream
	stream.call("kotlin_set_playback", playback.get_instance_id())
	var player := VideoStreamPlayer.new()
	root.add_child(player)
	player.stream = stream
	var started := true
	var paused := true
	var resumed := true
	var stopped := true
	for _cycle in range(2):
		var playing_reads: int = playback.call("kotlin_worker_playing")
		var first_update: int = playback.call("kotlin_updates")
		player.play()
		var saw_playing := await _wait_for_worker(playback, &"kotlin_worker_playing", playing_reads)
		await process_frame
		started = started and saw_playing and player.is_playing() and playback.call("kotlin_updates") > first_update
		var paused_reads: int = playback.call("kotlin_worker_paused")
		player.paused = true
		var parked: int = playback.call("kotlin_updates")
		var saw_pause := await _wait_for_worker(playback, &"kotlin_worker_paused", paused_reads)
		await process_frame
		paused = paused and saw_pause and player.paused and playback.call("kotlin_updates") == parked
		playing_reads = playback.call("kotlin_worker_playing")
		player.paused = false
		var saw_resume := await _wait_for_worker(playback, &"kotlin_worker_playing", playing_reads)
		await process_frame
		resumed = resumed and saw_resume and not player.paused and playback.call("kotlin_updates") > parked
		player.stop()
		var count: int = playback.call("kotlin_worker_playing") + playback.call("kotlin_worker_paused")
		var up: int = playback.call("kotlin_updates")
		for _j in range(5):
			await process_frame
		stopped = (stopped and not player.is_playing() and playback.call("kotlin_updates") == up
			and playback.call("kotlin_worker_playing") + playback.call("kotlin_worker_paused") == count)
	var playback_ref: WeakRef = weakref(playback)
	var stream_ref: WeakRef = weakref(stream)
	player.stream = null
	player.free()
	playback = null
	stream = null
	await _release_managed()
	var cleanup := playback_ref.get_ref() == null and stream_ref.get_ref() == null
	print("VIDEO_WORKER_PAUSE started=", started, " paused=", paused, " resumed=", resumed,
		" stopped=", stopped, " cleanup=", cleanup)
	quit(0 if started and paused and resumed and stopped and cleanup else 1)
