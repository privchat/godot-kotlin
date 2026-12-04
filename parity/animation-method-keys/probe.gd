extends SceneTree

class LocalRelay:
	extends Node

	func insert_key(animation: Animation, track: int, data: Gradient) -> bool:
		var key := {"method": &"initial_key", "args": [data, 9007199254740993, &"first", _metadata()]}
		return animation.track_insert_key(track, 0.25, key, 0.75) == 0

	func replace_key(animation: Animation, track: int, data: Gradient) -> bool:
		var key := {"method": &"replacement_key", "args": [data, 9007199254740995, &"second", _metadata()]}
		animation.track_set_key_value(track, 0, key)
		return true

	func _metadata() -> Array:
		return [null, {"offset": Vector2(3, 4), "name": &"payload"}]

	func clear_key(animation: Animation, track: int) -> void:
		animation.track_remove_key(track, 0)

class Target:
	extends Node
	var seen: Array[String] = []
	var unrelated: int = 0

	func initial_key(data: Gradient, exact: int, label: StringName, metadata: Array) -> void:
		if data != null and exact == 9007199254740993 and label == &"first" and data.get_color(0) == Color.RED and _valid(metadata):
			seen.append("initial")

	func replacement_key(data: Gradient, exact: int, label: StringName, metadata: Array) -> void:
		if data != null and exact == 9007199254740995 and label == &"second" and data.get_color(0) == Color.BLUE and _valid(metadata):
			seen.append("replacement")

	func _valid(metadata: Array) -> bool:
		return metadata == [null, {"offset": Vector2(3, 4), "name": &"payload"}]

func _initialize() -> void:
	call_deferred("_run")

func _player(animation: Animation) -> AnimationPlayer:
	var library := AnimationLibrary.new()
	library.add_animation(&"verified", animation)
	var player := AnimationPlayer.new()
	player.root_node = NodePath("..")
	player.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	player.callback_mode_method = AnimationMixer.ANIMATION_CALLBACK_MODE_METHOD_IMMEDIATE
	player.add_animation_library(&"", library)
	root.add_child(player)
	return player

func _run_frame(player: AnimationPlayer) -> void:
	player.stop()
	player.play(&"verified")
	player.advance(0.0)
	player.advance(0.5)
	player.stop()

func _run() -> void:
	var relay: Node
	if "--stock" in OS.get_cmdline_user_args():
		relay = LocalRelay.new()
	else:
		var script := load("res://scripts/kotlin_animation_method_keys.kt")
		if script == null or not script.can_instantiate():
			quit(1)
			return
		relay = script.new()
	root.add_child(relay)
	var target := Target.new()
	target.name = "TrackTarget"
	root.add_child(target)
	var animation := Animation.new()
	var track := animation.add_track(Animation.TYPE_METHOD)
	animation.track_set_path(track, NodePath("TrackTarget"))
	var unrelated := animation.add_track(Animation.TYPE_VALUE)
	animation.track_set_path(unrelated, NodePath("TrackTarget:unrelated"))
	var first := Gradient.new()
	first.set_color(0, Color.RED)
	var second := Gradient.new()
	second.set_color(0, Color.BLUE)
	var ids := [first.get_instance_id(), second.get_instance_id()]
	var changes := [0]
	animation.changed.connect(func() -> void: changes[0] += 1)
	var inserted: bool = relay.call("insert_key", animation, track, first)
	var player := _player(animation)
	_run_frame(player)
	var initial := target.seen == ["initial"] and animation.method_track_get_name(track, 0) == &"initial_key"
	var bounds := true
	if relay.has_method("reject_invalid"):
		var refused: bool = relay.call("reject_invalid", animation, track, unrelated, first)
		var intact: bool = changes[0] == 1 and animation.track_get_key_count(track) == 1 \
			and animation.method_track_get_name(track, 0) == &"initial_key" and animation.track_get_key_count(unrelated) == 0
		bounds = refused and intact
		print("ANIMATION_METHOD_KEYS_NATIVE refused=", refused, " intact=", intact)
	var replaced: bool = relay.call("replace_key", animation, track, second)
	_run_frame(player)
	var preserved := animation.track_get_key_count(track) == 1 and animation.track_get_key_time(track, 0) == 0.25 \
		and animation.track_get_key_transition(track, 0) == 0.75 and animation.track_get_key_count(unrelated) == 0 \
		and target.seen == ["initial", "replacement"]
	var saved := _roundtrip(animation, target)
	relay.call("clear_key", animation, track)
	_run_frame(player)
	var cleared := animation.track_get_key_count(track) == 0 and target.seen.size() == 4
	var signaled: bool = changes[0] == 3
	first = null
	second = null
	if relay.has_method("settle_managed_references"):
		relay.call("settle_managed_references")
	var released := false
	for _frame in range(8):
		await process_frame
		released = not is_instance_id_valid(ids[0]) and not is_instance_id_valid(ids[1])
		if released:
			break
	var failures := 0 if inserted and initial and bounds and replaced and preserved and saved and cleared and signaled and released else 1
	print("ANIMATION_METHOD_KEYS inserted=", inserted, " initial=", initial, " replaced=", replaced,
		" preserved=", preserved, " saved=", saved, " cleared=", cleared, " signaled=", signaled, " released=", released)
	print("ANIMATION_METHOD_KEYS_RESULT failures=", failures)
	quit(failures)

func _roundtrip(animation: Animation, target: Target) -> bool:
	for extension in ["tres", "res"]:
		var path := "user://animation-method-keys.%s" % extension
		if ResourceSaver.save(animation, path) != OK:
			return false
		var copy := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) as Animation
		DirAccess.remove_absolute(path)
		if copy == null or copy.method_track_get_name(0, 0) != &"replacement_key":
			return false
		var reloaded := _player(copy)
		var before := target.seen.size()
		_run_frame(reloaded)
		reloaded.free()
		if target.seen.size() != before + 1 or target.seen.back() != "replacement":
			return false
	return true
