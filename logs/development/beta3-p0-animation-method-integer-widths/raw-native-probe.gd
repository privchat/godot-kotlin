extends SceneTree

func _initialize() -> void:
	var animation := Animation.new()
	animation.add_track(Animation.TYPE_VALUE)
	animation.add_track(Animation.TYPE_VALUE)
	animation.track_insert_key(0, 0.0, "original")
	animation.track_insert_key(1, 0.0, "other")
	var oversized := 1 << 32
	animation.track_set_key_value(oversized, oversized, "overwritten")
	var aliased_value: bool = animation.track_get_key_value(0, 0) == "overwritten"
	animation.remove_track(oversized)
	var aliased_removal: bool = animation.get_track_count() == 1 and animation.track_get_key_value(0, 0) == "other"
	print("ANIMATION_INT32_RAW aliased_value=", aliased_value, " aliased_removal=", aliased_removal)
	quit(0 if aliased_value and aliased_removal else 1)
