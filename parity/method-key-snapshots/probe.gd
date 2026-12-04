extends SceneTree

class LocalRelay:
	extends Node

	func transfer(source: Animation, target: Animation, expected_id: int) -> bool:
		var key: Dictionary = source.track_get_key_value(0, 0)
		var time := source.track_get_key_time(0, 0)
		var transition := source.track_get_key_transition(0, 0)
		source.track_remove_key(0, 0)
		return time == 0.25 and transition == 0.75 and key.method is StringName and key.method == &"collect" \
			and key.args[0].asset.get_instance_id() == expected_id and key.args[0].asset == key.args[0].repeat \
			and key.args[0].channels is PackedByteArray and key.args[1] is PackedFloat64Array and key.args[2] == null \
			and target.track_insert_key(0, time, key, transition) == 0

class Receiver:
	extends Node
	var calls: int = 0

	func collect(payload: Dictionary, levels: PackedFloat64Array, optional: Variant) -> void:
		var asset: Gradient = payload.asset
		if asset != null and asset == payload.repeat and asset.get_color(0) == Color.RED \
			and payload.channels == PackedByteArray([17, 127, 255]) \
			and levels == PackedFloat64Array([1.125, -3.75]) and optional == null:
			calls += 1

func _initialize() -> void:
	call_deferred("_run")

func _track() -> Animation:
	var animation := Animation.new()
	animation.add_track(Animation.TYPE_METHOD)
	animation.track_set_path(0, NodePath("Receiver"))
	return animation

func _play(animation: Animation, receiver: Receiver) -> bool:
	if animation == null or animation.track_get_key_count(0) != 1 or animation.track_get_key_time(0, 0) != 0.25 \
		or animation.track_get_key_transition(0, 0) != 0.75:
		return false
	var library := AnimationLibrary.new()
	library.add_animation(&"verified", animation)
	var player := AnimationPlayer.new()
	player.root_node = NodePath("..")
	player.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	player.callback_mode_method = AnimationMixer.ANIMATION_CALLBACK_MODE_METHOD_IMMEDIATE
	player.add_animation_library(&"", library)
	root.add_child(player)
	var previous := receiver.calls
	player.play(&"verified")
	player.advance(0.0)
	player.advance(0.5)
	player.stop()
	player.free()
	return receiver.calls == previous + 1

func _round_trip(animation: Animation, receiver: Receiver, extension: String) -> bool:
	var path := "user://method-key-snapshots" + extension
	var saved := ResourceSaver.save(animation, path) == OK
	var loaded := ResourceLoader.load(path, "Animation", ResourceLoader.CACHE_MODE_IGNORE) as Animation if saved else null
	var result := _play(loaded, receiver)
	DirAccess.remove_absolute(path)
	return result

func _run() -> void:
	var relay: Node
	if "--stock" in OS.get_cmdline_user_args():
		relay = LocalRelay.new()
	else:
		var script := load("res://scripts/kotlin_method_key_snapshots.kt")
		if script == null or not script.can_instantiate():
			quit(1)
			return
		relay = script.new()
	root.add_child(relay)
	var receiver := Receiver.new()
	receiver.name = &"Receiver"
	root.add_child(receiver)
	var source := _track()
	var target := _track()
	var asset := Gradient.new()
	asset.set_color(0, Color.RED)
	var asset_id := asset.get_instance_id()
	source.track_insert_key(0, 0.25, {
		"method": &"collect",
		"args": [{"asset": asset, "repeat": asset, "channels": PackedByteArray([17, 127, 255])},
			PackedFloat64Array([1.125, -3.75]), null],
	}, 0.75)
	source.add_track(Animation.TYPE_VALUE)
	source.track_insert_key(1, 0.25, 13)
	asset = null
	var rejected := true
	if relay.has_method("reject_invalid"):
		rejected = relay.call("reject_invalid", source) and source.track_get_key_count(0) == 1
		print("METHOD_KEY_SNAPSHOTS_NATIVE rejected=", rejected)
	var copied: bool = relay.call("transfer", source, target, asset_id)
	var detached: bool = copied and source.track_get_key_count(0) == 0 and source.track_get_key_value(1, 0) == 13 \
		and is_instance_id_valid(asset_id)
	var played := _play(target, receiver)
	var text := _round_trip(target, receiver, ".tres")
	var binary := _round_trip(target, receiver, ".res")
	source = null
	target = null
	if relay.has_method("settle_managed_references"):
		relay.call("settle_managed_references")
	var released := not is_instance_id_valid(asset_id)
	receiver.free()
	relay.free()
	print("METHOD_KEY_SNAPSHOTS copied=", copied, " detached=", detached, " played=", played,
		" text=", text, " binary=", binary, " released=", released)
	var ok: bool = rejected and copied and detached and played and text and binary and released
	print("METHOD_KEY_SNAPSHOTS_RESULT failures=", 0 if ok else 1)
	quit(0 if ok else 1)
