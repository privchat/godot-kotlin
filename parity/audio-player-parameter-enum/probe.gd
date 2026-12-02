@tool
extends EditorPlugin

const SCRIPT := "@SCRIPT@"
const MODE := &"parameters/mode"
const ENABLED := &"parameters/enabled"
const OUTPUT := "res://parameter-enum.tscn"
const LABELS := ["Off", "Explore", "战斗"]

class ObservePlayback extends AudioStreamPlayback:
	var received := -1
	var calls := 0

	func _set_parameter(name: StringName, value: Variant) -> void:
		if name == &"mode" and typeof(value) == TYPE_INT:
			received = value
			calls += 1

func _enter_tree() -> void:
	check.call_deferred()

func check() -> void:
	await frames(12)
	var authored := load(SCRIPT) as Script
	if authored == null or not authored.can_instantiate():
		result(false)
		return
	var stream: AudioStream = authored.new()
	var player := AudioStreamPlayer.new()
	add_child(player)
	player.stream = stream
	var mode := property_info(player, MODE)
	var schema: bool = mode.get("hint") == PROPERTY_HINT_ENUM and mode.get("hint_string") == ",".join(LABELS) \
		and mode.get("type") == TYPE_INT and player.get(MODE) == 1 and player.get(ENABLED) == true
	var inspector := EditorInterface.get_inspector()
	EditorInterface.inspect_object(player, "", true)
	await frames(12)
	var options := find_options(inspector)
	var native_control := options != null and options.item_count == 3 and options.selected >= 0
	var combat := -1
	if native_control:
		var actual := {}
		for index in range(options.item_count):
			var value: int = options.get_item_metadata(index)
			actual[value] = options.get_item_text(index)
			if value == 2:
				combat = index
		native_control = actual == {0: LABELS[0], 1: LABELS[1], 2: LABELS[2]} and combat >= 0 \
			and options.get_item_metadata(options.selected) == 1
	if native_control:
		options.get_popup().emit_signal(&"index_pressed", combat)
	await frames(3)
	var edited: bool = player.get(MODE) == 2

	var packed := PackedScene.new()
	var saved := packed.pack(player) == OK and ResourceSaver.save(packed, OUTPUT) == OK
	var reloaded := ResourceLoader.load(OUTPUT, "PackedScene", ResourceLoader.CACHE_MODE_IGNORE) as PackedScene if saved else null
	var restored := reloaded.instantiate() as AudioStreamPlayer if reloaded != null else null
	var serialized: bool = restored != null and restored.get(MODE) == 2 and property_info(restored, MODE).get("hint") == PROPERTY_HINT_ENUM
	if restored != null:
		restored.free()
	reloaded = null
	packed = null
	var generated := AudioStreamGenerator.new()
	var playback := generated.instantiate_playback()
	playback.set_script(ObservePlayback)
	stream.call(&"set_playback", playback.get_instance_id())
	player.play()
	var applied: bool = playback.get(&"received") == 2 and playback.get(&"calls") == 1
	player.stop()
	EditorInterface.inspect_object(null, "", true)
	player.stream = null
	var player_id := player.get_instance_id()
	player.free()
	var playback_id := playback.get_instance_id()
	var stream_id := stream.get_instance_id()
	playback.set_script(null)
	playback = null
	generated = null
	stream.set_script(null)
	stream = null

	var refused := true
	for sample in range(1, 6):
		var bad: AudioStream = authored.new()
		bad.call(&"configure", sample)
		var receiver := AudioStreamPlayer.new()
		receiver.stream = bad
		refused = refused and property_info(receiver, MODE).is_empty() and property_info(receiver, ENABLED).is_empty()
		receiver.free()
		bad.set_script(null)
		bad = null
	await frames(24)
	var cleanup := not is_instance_id_valid(player_id) and not is_instance_id_valid(playback_id) and not is_instance_id_valid(stream_id)
	print("CSHARP_AUDIO_PLAYER_PARAMETER_ENUM schema=", schema, " native_control=", native_control,
		" edited=", edited, " serialized=", serialized, " applied=", applied, " refused=", refused, " cleanup=", cleanup)
	result(schema and native_control and edited and serialized and applied and refused and cleanup)

func property_info(player: AudioStreamPlayer, name: StringName) -> Dictionary:
	for info in player.get_property_list():
		if info.name == name:
			return info
	return {}

func find_options(inspector: EditorInspector) -> OptionButton:
	for property in inspector.find_children("*", "EditorProperty", true, false):
		if property.get_edited_property() == MODE:
			var options := property.find_children("*", "OptionButton", true, false)
			return options[0] if options.size() == 1 else null
	return null

func frames(count: int) -> void:
	for frame in count:
		await get_tree().process_frame
		if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs") and frame % 4 == 3:
			var collector := Node.new()
			collector.set_script(load("res://scripts/BuildProfileLifetime.cs"))
			collector.call(&"CollectWrappers")
			collector.free()

func result(passed: bool) -> void:
	print("CSHARP_AUDIO_PLAYER_PARAMETER_ENUM_RESULT failures=", 0 if passed else 1)
	get_tree().quit(0 if passed else 1)
