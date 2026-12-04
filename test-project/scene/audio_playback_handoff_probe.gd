extends Node

const SCRIPT := "res://scripts/kotlin_audio_playback_handoff.kt"
const WAV_SAMPLE_RATE := 8000
const FRAMES := 236
const REPEATS := 5


func _ready() -> void:
	if DisplayServer.get_name() != "headless":
		get_tree().quit(1)
		return
	var script: Script = load(SCRIPT)
	if script == null or not script.can_instantiate():
		print("AUDIO_PLAYBACK_HANDOFF fixture=false")
		get_tree().quit(1)
		return

	var source := AudioStreamWAV.new()
	source.format = AudioStreamWAV.FORMAT_8_BITS
	source.mix_rate = WAV_SAMPLE_RATE
	var bytes := PackedByteArray()
	bytes.resize(FRAMES)
	bytes.fill(0)
	source.data = bytes

	var stream := AudioStream.new()
	stream.set_script(script)
	stream.call(&"configure", source)
	var ids: Array[int] = []
	var valid := true
	for index in range(REPEATS):
		var playback := stream.instantiate_playback()
		valid = valid and playback is AudioStreamPlayback
		if playback != null:
			var object_id := playback.get_instance_id()
			valid = valid and not ids.has(object_id)
			ids.append(object_id)
			if index == 0:
				playback.start()
				valid = valid and playback.is_playing() and playback.mix_audio(1.0, 8).size() == 8
				playback.stop()
				valid = valid and not playback.is_playing()
			playback = null
	for frame in range(8):
		await get_tree().process_frame
	var live := 0
	for object_id in ids:
		if is_instance_id_valid(object_id):
			live += 1
	var owner_alive: bool = is_instance_valid(stream) and stream.get_script() == script
	var source_alive := is_instance_valid(source) and source.get_length() > 0.0
	var scope_ok := true
	if stream.has_method(&"configure_handoff"):
		scope_ok = _check_transfer_guards(script, source, stream)
	stream.set_script(null)
	stream = null
	for frame in range(8):
		await get_tree().process_frame
	var after_dispose := 0
	for object_id in ids:
		if is_instance_id_valid(object_id):
			after_dispose += 1
	var passed: bool = scope_ok and valid and ids.size() == REPEATS and live == 0 and owner_alive and source_alive and after_dispose == 0
	print("AUDIO_PLAYBACK_HANDOFF fresh=", valid, " count=", ids.size(), " live=", live,
		" owner_alive=", owner_alive, " source_alive=", source_alive, " after_dispose=", after_dispose)
	print("AUDIO_PLAYBACK_HANDOFF_RESULT failures=", 0 if passed else 1)
	get_tree().quit(0 if passed else 1)


func _check_transfer_guards(script: Script, source: AudioStreamWAV, stream: AudioStream) -> bool:
	var donor := AudioStream.new()
	donor.set_script(script)
	donor.call(&"configure", source)
	donor.call(&"configure_handoff", true)
	stream.call(&"configure_handoff", true)

	var borrowed := source.instantiate_playback()
	stream.call(&"hold_borrowed", borrowed)
	var borrowed_intact := stream.instantiate_playback() == null and is_instance_valid(borrowed)
	borrowed = null

	var owned: AudioStreamPlayback = donor.call(&"hold_owned")
	var foreign_preserved := owned != null and stream.instantiate_playback() == null
	var transferred := donor.instantiate_playback()
	var once := transferred != null and transferred == owned and donor.instantiate_playback() == null
	var consumed_id := transferred.get_instance_id() if transferred != null else 0
	owned = null
	transferred = null
	var reclaimed := consumed_id != 0 and not is_instance_id_valid(consumed_id)

	var old_incarnation: AudioStreamPlayback = donor.call(&"hold_owned")
	donor.set_script(null)
	donor.set_script(script)
	donor.call(&"configure", source)
	donor.call(&"configure_handoff", true)
	var stale_rejected := old_incarnation != null and donor.instantiate_playback() == null
	var stale_id := old_incarnation.get_instance_id() if old_incarnation != null else 0
	old_incarnation = null
	stale_rejected = stale_rejected and stale_id != 0 and not is_instance_id_valid(stale_id)
	donor.set_script(null)
	donor = null
	stream.call(&"configure_handoff", false)

	print("AUDIO_PLAYBACK_SCOPE borrowed=", borrowed_intact, " foreign=", foreign_preserved,
		" once=", once, " reclaimed=", reclaimed, " old_incarnation=", stale_rejected)
	return borrowed_intact and foreign_preserved and once and reclaimed and stale_rejected
