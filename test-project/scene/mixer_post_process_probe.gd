extends Node

# AnimationMixer::post_process_key_value calls this override before applying value-track values. Sampling is manual
# so the same engine time drives Kotlin, a GDScript twin and the default AnimationPlayer. No method named
# _post_process_key_value is invoked by this driver.
class Twin extends AnimationPlayer:
	var calls := 0
	var valid_arguments := true
	var target_id := 0
	var transform_values := true

	func _post_process_key_value(animation: Animation, track: int, value: Variant, object_id: int, object_sub_idx: int) -> Variant:
		calls += 1
		valid_arguments = valid_arguments and animation.resource_name == "PostProcessClip" and animation.get_track_count() == 2 \
			and track in [0, 1] and object_id == target_id and object_sub_idx == -1
		if not transform_values:
			return value
		if value is float:
			return value * 2.0 + 1.0
		if value is Vector2:
			return value + Vector2(10, -5)
		return value

var failures := 0

func _check(condition: bool, message: String) -> void:
	if not condition:
		failures += 1
		print("MIXER_POST_PROCESS_FAIL ", message)

func _ledger() -> Dictionary:
	var probe: Object = ClassDB.instantiate(&"KotlinScript") if ClassDB.class_exists(&"KotlinScript") else null
	if probe == null:
		return {}
	var state: String = probe.call("probe_state")
	var result := {}
	for key in ["instances_alive", "instance_create", "instance_free", "owned_live", "conn_live", "cb_held_live", "script_refs_held", "pending_release"]:
		result[key] = int(state.get_slice(key + "=", 1).get_slice(" ", 0).get_slice("]", 0))
	return result

func _rig(player: AnimationPlayer) -> Node2D:
	var holder := Node2D.new()
	var target := Node2D.new()
	target.name = "Target"
	holder.add_child(target)
	holder.add_child(player)
	add_child(holder)
	var animation := Animation.new()
	animation.resource_name = "PostProcessClip"
	animation.length = 1.0
	var rotation := animation.add_track(Animation.TYPE_VALUE)
	animation.track_set_path(rotation, NodePath("Target:rotation"))
	animation.track_insert_key(rotation, 0.0, 0.0)
	animation.track_insert_key(rotation, 1.0, 2.0)
	var position := animation.add_track(Animation.TYPE_VALUE)
	animation.track_set_path(position, NodePath("Target:position"))
	animation.track_insert_key(position, 0.0, Vector2(0, 0))
	animation.track_insert_key(position, 1.0, Vector2(4, 8))
	var library := AnimationLibrary.new()
	library.add_animation(&"clip", animation)
	player.add_animation_library(&"", library)
	player.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	return target

func _sample(player: AnimationPlayer, target: Node2D) -> Vector3:
	player.play(&"clip")
	player.advance(0.0)
	player.seek(0.5, true)
	return Vector3(target.rotation, target.position.x, target.position.y)

func _ready() -> void:
	var before := _ledger()
	var managed_gc: RefCounted
	var collector_path := "res://scripts/MixerPostProcessGc.cs"
	if ResourceLoader.exists(collector_path):
		var collector := load(collector_path) as Script
		managed_gc = collector.new()
	for round in 3:
		var player := AnimationPlayer.new()
		player.set_script(load("res://scripts/kotlin_mixer_post_process.kt"))
		var target := _rig(player)
		player.call("kotlin_configure", target.get_instance_id(), true)
		var twin := Twin.new()
		var twin_target := _rig(twin)
		twin.target_id = twin_target.get_instance_id()
		var native := AnimationPlayer.new()
		var native_target := _rig(native)
		var script_value := _sample(player, target)
		var twin_value := _sample(twin, twin_target)
		var native_value := _sample(native, native_target)
		var state := str(player.call("kotlin_state"))
		print("MIXER_POST_PROCESS round=", round, " script=", script_value, " twin=", twin_value, " native=", native_value, " state=", state)
		_check(script_value.is_equal_approx(Vector3(3, 12, -1)) and script_value.is_equal_approx(twin_value), "script and twin transformed values disagree")
		_check(native_value.is_equal_approx(Vector3(1, 2, 4)), "default player did not apply untransformed keys")
		_check(state.ends_with(" valid=true") and int(state.get_slice("calls=", 1).get_slice(" ", 0)) > 0 \
			and twin.calls > 0 and twin.valid_arguments, "engine callback arguments were not received")
		player.call("kotlin_configure", target.get_instance_id(), false)
		twin.transform_values = false
		_check(_sample(player, target).is_equal_approx(native_value) and _sample(twin, twin_target).is_equal_approx(native_value), "identity callback did not preserve source values")
		var owner_id := player.get_instance_id()
		var weak_animation: WeakRef = weakref(player.get_animation(&"clip"))
		for root in [target.get_parent(), twin_target.get_parent(), native_target.get_parent()]:
			root.free()
		await get_tree().process_frame
		if managed_gc != null and weak_animation.get_ref() != null:
			managed_gc.call("collect_wrappers")
			await get_tree().process_frame
		_check(not is_instance_id_valid(owner_id) and weak_animation.get_ref() == null, "player or animation retained after rig destruction")
	var after := _ledger()
	if ClassDB.class_exists(&"KotlinScript"):
		for key in ["instances_alive", "owned_live", "conn_live", "cb_held_live", "script_refs_held", "pending_release"]:
			_check(after[key] == before[key], "%s changed %s -> %s" % [key, before[key], after[key]])
		_check(after["instance_create"] - before["instance_create"] == 3 and after["instance_free"] - before["instance_free"] == 3, "script instances did not balance")
		print("MIXER_LEDGER before=", before, " after=", after)
	print("MIXER_POST_PROCESS_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "mixer_post_process_probe", failures)
