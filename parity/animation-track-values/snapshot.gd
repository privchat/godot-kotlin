extends SceneTree

const SOURCE := "res://scripts/kotlin_animation_track_values.kt"

class AnimatedPayload extends Node:
	var payload: Variant

func _initialize() -> void:
	verify.call_deferred()

func value(revision: int, color: Color) -> Dictionary:
	var gradient := Gradient.new()
	gradient.set_color(0, color)
	var nested: Dictionary[int, String] = {-2: "关键帧"}
	var payload: Dictionary[StringName, Variant] = {
		&"revision": revision, &"gradient": gradient, &"packed": PackedByteArray([0, 128, 255]), &"nested": nested,
	}
	return payload

func matches(payload: Variant, revision: int, color: Color) -> bool:
	if not payload is Dictionary or payload.get_typed_key_builtin() != TYPE_STRING_NAME:
		return false
	var gradient: Variant = payload.get(&"gradient")
	var nested: Variant = payload.get(&"nested")
	return (payload.get(&"revision") == revision and gradient is Gradient and gradient.get_color(0) == color
		and nested is Dictionary and nested.get_typed_key_builtin() == TYPE_INT
		and nested.get_typed_value_builtin() == TYPE_STRING and nested.get(-2) == "关键帧"
		and typeof(payload.get(&"packed")) == TYPE_PACKED_BYTE_ARRAY and payload[&"packed"] == PackedByteArray([0, 128, 255]))

func probe_player(animation: Animation) -> bool:
	var player := AnimationPlayer.new()
	var receiver := AnimatedPayload.new()
	receiver.name = &"Payload"
	var library := AnimationLibrary.new()
	var registered := library.add_animation(&"snapshot", animation) == OK and player.add_animation_library(&"", library) == OK
	root.add_child(receiver)
	root.add_child(player)
	player.play(&"snapshot")
	player.advance(0.0)
	var first := matches(receiver.payload, 9007199254740993, Color.RED)
	player.advance(0.5)
	var second := matches(receiver.payload, 9007199254740995, Color.GREEN)
	player.free()
	receiver.free()
	return registered and first and second

func verify() -> void:
	var script := load(SOURCE) as Script
	var owner: Node = script.new() as Node if script and script.can_instantiate() else null
	if owner == null:
		quit(1)
		return
	var source := Animation.new()
	source.add_track(Animation.TYPE_VALUE)
	source.track_insert_key(0, 0.0, value(9007199254740993, Color.RED))
	source.track_insert_key(0, 0.25, value(9007199254740995, Color.GREEN))
	var clip := Animation.new()
	clip.length = 1.0
	clip.add_track(Animation.TYPE_VALUE)
	clip.track_set_path(0, NodePath("Payload:payload"))
	clip.value_track_set_update_mode(0, Animation.UPDATE_DISCRETE)
	clip.add_track(Animation.TYPE_METHOD)
	var supported := owner.has_method("author_value_snapshots")
	var authored: bool = supported and owner.call("author_value_snapshots", source, clip) == true
	var has_guard := owner.has_method("value_snapshot_refusals")
	var guarded: bool = not has_guard or owner.call("value_snapshot_refusals", source, clip) == true
	clip.remove_track(1)
	source = null
	var first := authored and matches(clip.track_get_key_value(0, 0), 9007199254740993, Color.RED)
	var replaced := (authored and matches(clip.track_get_key_value(0, 1), 9007199254740995, Color.GREEN)
		and clip.track_get_key_time(0, 1) == 0.25 and clip.track_get_key_transition(0, 1) == 0.5)
	var path := "user://typed-animation-keys-%s.tres" % OS.get_process_id()
	var saved := authored and ResourceSaver.save(clip, path) == OK
	var restored: Animation = ResourceLoader.load(path, "Animation", ResourceLoader.CACHE_MODE_IGNORE) as Animation if saved else null
	var reloaded := (restored != null and matches(restored.track_get_key_value(0, 0), 9007199254740993, Color.RED)
		and matches(restored.track_get_key_value(0, 1), 9007199254740995, Color.GREEN))
	clip = null
	var played := reloaded and probe_player(restored)
	if saved:
		DirAccess.remove_absolute(path)
	owner.free()
	print("ANIMATION_VALUE_SNAPSHOT authored=", first, " replaced=", replaced, " saved=", saved,
		" reloaded=", reloaded, " played=", played)
	if has_guard:
		print("ANIMATION_VALUE_SNAPSHOT_GUARD rejected=", guarded)
	quit(0 if first and replaced and saved and reloaded and played and guarded else 1)
