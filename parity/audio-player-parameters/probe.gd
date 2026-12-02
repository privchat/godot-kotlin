extends SceneTree

func _initialize() -> void:
	_probe.call_deferred()

func _exercise(player: Node) -> bool:
	var stream_script: Script = load("@STREAM@")
	var playback_script: Script = load("@PLAYBACK@")
	var stream: AudioStream = stream_script.new()
	var generator := AudioStreamGenerator.new()
	var playback: AudioStreamPlayback = generator.instantiate_playback()
	playback.set_script(playback_script)
	stream.call("kotlin_set_playback", playback.get_instance_id())
	root.add_child(player)
	player.set("stream", stream)
	var prefix := "parameters/"
	var initial: bool = player.get(prefix + "counter") == 9223372036854775807 and player.get(prefix + "gain") == 0.125
	player.set(prefix + "counter", -9223372036854775807 - 1)
	player.set(prefix + "enabled", true)
	player.call("play")
	for _i in range(12):
		if not String(playback.call("kotlin_parameter_state")).begins_with("calls=0 "):
			break
		await physics_frame
	var staged := String(playback.call("kotlin_parameter_state"))
	var transfer := staged == "calls=4 enabled=true counter=-9223372036854775808 gain=0.125 label=行🎮"
	player.set(prefix + "gain", 0.25)
	player.set(prefix + "label", null)
	var after := String(playback.call("kotlin_parameter_state"))
	var changed := after == "calls=6 enabled=true counter=-9223372036854775808 gain=0.25 label=null"
	player.set(prefix + "unregistered", 99)
	var unknown := String(playback.call("kotlin_parameter_state")) == after
	player.call("stop")
	player.set("stream", null)
	player.free()
	stream.set_script(null)
	playback.set_script(null)
	var release_script := "res://scripts/AudioPlayerParametersLifetime.cs"
	if ResourceLoader.exists(release_script):
		var releaser := Node.new()
		releaser.set_script(load(release_script))
		releaser.call("release_wrappers", stream, playback)
		releaser.free()
	var stream_ref: WeakRef = weakref(stream)
	var playback_ref: WeakRef = weakref(playback)
	stream = null
	playback = null
	generator = null
	var lifetime: Node
	var helper := "res://scripts/BuildProfileLifetime.cs"
	if ResourceLoader.exists(helper):
		lifetime = Node.new()
		lifetime.set_script(load(helper))
	for i in range(48):
		if stream_ref.get_ref() == null and playback_ref.get_ref() == null:
			break
		if lifetime != null and i % 8 == 0:
			lifetime.call("CollectWrappers")
		await create_timer(0.015).timeout
	if lifetime != null:
		lifetime.free()
	var released := stream_ref.get_ref() == null and playback_ref.get_ref() == null
	print("AUDIO_TUNING initial=", initial, " transfer=", transfer, " changed=", changed,
		" unknown=", unknown, " released=", released, " observed_initial=", staged, " observed_changed=", after)
	return initial and transfer and changed and unknown and released

func _probe() -> void:
	var three := await _exercise(AudioStreamPlayer.new())
	three = (await _exercise(AudioStreamPlayer2D.new())) and three
	three = (await _exercise(AudioStreamPlayer3D.new())) and three
	await process_frame
	print("AUDIO_TUNING_RESULT passed=", three)
	quit(0 if three else 1)
