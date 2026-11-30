extends SceneTree

const SOURCE := "res://scripts/kotlin_animation_track_values.kt"

func _initialize() -> void:
	_probe.call_deferred()

func _collect() -> void:
	if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
		var gc := Node.new()
		gc.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _frame in range(3):
			gc.call("CollectWrappers")
			await process_frame
		gc.free()
	await process_frame

func _insert(animation: Animation) -> WeakRef:
	var gradient := Gradient.new()
	var typed: Dictionary[int, String] = {-2: "frame"}
	animation.track_insert_key(0, 0.0, gradient)
	animation.track_insert_key(1, 0.0, {"packed": PackedByteArray([32, 255]), "typed": typed})
	return weakref(gradient)

func _remove(animation: Animation) -> void:
	animation.track_remove_key(0, 0)
	animation.track_remove_key(1, 0)

func _probe() -> void:
	var script := load(SOURCE) as Script
	var owner := script.new() as Node if script and script.can_instantiate() else null
	if owner == null:
		print("ANIMATION_TRACK_VALUES_RESULT failures=1 mount=false")
		quit(1)
		return
	var animation := Animation.new()
	animation.add_track(Animation.TYPE_VALUE)
	animation.add_track(Animation.TYPE_VALUE)
	animation.add_track(Animation.TYPE_METHOD)
	animation.value_track_set_update_mode(0, Animation.UPDATE_DISCRETE)
	var first := _insert(animation)
	var read: bool = owner.call("read_tracks", animation) == true
	var editable := Animation.new()
	var edited: bool = owner.call("edit_track_indices", editable) == true
	var refusals := true
	if not "--shared" in OS.get_cmdline_user_args():
		refusals = owner.call("rejects_tracks", animation) == true
		print("ANIMATION_TRACK_VALUES_KOTLIN refused=", refusals)
		var bounds: bool = owner.call("rejects_track_indices", editable) == true
		print("ANIMATION_TRACK_WIDTH_KOTLIN refused_without_mutation=", bounds)
		refusals = refusals and bounds
	print("ANIMATION_TRACK_WIDTH_SHARED edited=", edited)
	_remove(animation)
	await _collect()
	var preserved: bool = animation.track_get_key_count(0) == 0 and animation.track_get_key_count(1) == 0 \
		and first.get_ref() != null and owner.call("survived") == true
	var early: bool = owner.call("release_tracks") == true
	await _collect()
	var released := early and first.get_ref() == null

	var second := _insert(animation)
	var reacquired: bool = owner.call("read_tracks", animation)
	_remove(animation)
	owner.free()
	owner = null
	await _collect()
	var dropped := reacquired and second.get_ref() == null
	print("ANIMATION_TRACK_VALUES_SHARED read=", read, " preserved=", preserved, " released=", released,
		" owner_drop=", dropped)
	var passed: bool = edited and read and preserved and released and dropped and refusals
	print("ANIMATION_TRACK_VALUES_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
