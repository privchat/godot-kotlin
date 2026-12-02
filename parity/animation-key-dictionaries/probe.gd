extends SceneTree

const SCRIPT := "@SCRIPT@"
const KEY := &"state"

class Target extends Node:
	var state: Dictionary = {}
	var strength: float = 0.0

func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	var holder := Node.new()
	var target := Target.new()
	var player := AnimationPlayer.new()
	player.set_script(load(SCRIPT))
	target.name = "Target"
	holder.add_child(target)
	holder.add_child(player)
	root.add_child(holder)

	var initial := {"title": "Quest", "details": {"tags": ["new", null, false], "score": 5}}
	var updated := {"title": "Quest", "details": {"tags": ["new", null, false, "visited"], "score": 6}}
	var typed: Array[int] = [7]
	var unsupported := {"ignored": [typed]}
	var clip := Animation.new()
	clip.length = 2.0
	var state_track := clip.add_track(Animation.TYPE_VALUE)
	clip.track_set_path(state_track, NodePath("Target:state"))
	clip.value_track_set_update_mode(state_track, Animation.UPDATE_DISCRETE)
	clip.track_insert_key(state_track, 0.0, initial)
	clip.track_insert_key(state_track, 1.0, unsupported)
	var strength_track := clip.add_track(Animation.TYPE_VALUE)
	clip.track_set_path(strength_track, NodePath("Target:strength"))
	clip.track_insert_key(strength_track, 0.0, 3.0)
	clip.track_insert_key(strength_track, 1.0, 4.0)
	var library := AnimationLibrary.new()
	library.add_animation(KEY, clip)
	player.add_animation_library(&"", library)
	player.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	player.play(KEY)
	player.advance(0.0)
	player.seek(0.0, true)
	var positive: bool = target.state == updated and is_equal_approx(target.strength, 6.0) and player.call(&"transformed_count") > 0
	var original: bool = clip.track_get_key_value(state_track, 0) == initial and initial["details"]["tags"].size() == 3

	player.call(&"set_identity", true)
	player.seek(0.0, true)
	var identity: bool = target.state == initial and is_equal_approx(target.strength, 6.0)
	var calls: int = player.call(&"transformed_count")
	player.seek(1.0, true)
	var ignored: Variant = target.state.get("ignored")
	var refused: bool = target.state == unsupported and ignored is Array and ignored[0].get_typed_builtin() == TYPE_INT \
		and is_equal_approx(target.strength, 8.0) and player.call(&"transformed_count") == calls
	player.call(&"set_identity", false)
	player.seek(0.0, true)
	var recovered: bool = target.state == updated and is_equal_approx(target.strength, 6.0) and player.call(&"transformed_count") > calls

	var player_id := player.get_instance_id()
	var target_id := target.get_instance_id()
	holder.free()
	await process_frame
	var cleanup := not is_instance_id_valid(player_id) and not is_instance_id_valid(target_id)
	var passed := positive and original and identity and refused and recovered and cleanup
	print("ANIMATION_KEY_DICTIONARIES_CASE positive=", positive, " original=", original, " identity=", identity,
		" refused=", refused, " recovered=", recovered, " cleanup=", cleanup)
	print("ANIMATION_KEY_DICTIONARIES_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
