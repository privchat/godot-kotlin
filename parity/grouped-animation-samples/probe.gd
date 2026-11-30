extends SceneTree

const TRACK_PATH := NodePath("Actor:position:x")


func _initialize() -> void:
	_probe.call_deferred()


func _matches(value: Variant, expected: Dictionary, element_type: int) -> bool:
	if not value is Dictionary or value.get_typed_key_builtin() != TYPE_STRING \
			or value.get_typed_value_builtin() != TYPE_ARRAY or value.size() != expected.size():
		return false
	for key in expected:
		var rows: Variant = value.get(key)
		if not rows is Array or rows.get_typed_builtin() != element_type or rows != expected[key]:
			return false
	return true


func _persisted(resource: Resource, values: Dictionary, times: Dictionary, extension: String) -> bool:
	var path := "user://grouped-animation-%d.%s" % [OS.get_process_id(), extension]
	if ResourceSaver.save(resource, path) != OK:
		return false
	var copy := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var removed := DirAccess.remove_absolute(path) == OK
	return removed and copy != null \
		and _matches(copy.get("sampleValues"), values, TYPE_PACKED_FLOAT32_ARRAY) \
		and _matches(copy.get("sampleTimes"), times, TYPE_PACKED_FLOAT64_ARRAY)


func _refuses_invalid(resource: Resource, values: Dictionary, times: Dictionary) -> bool:
	var bad_rows := []
	bad_rows.resize(257)
	bad_rows.fill(PackedFloat32Array())
	var too_many := PackedFloat64Array()
	too_many.resize(4097)
	for invalid in [{"bad": bad_rows}, {"bad": [PackedFloat64Array()]},
		{"bad": [PackedFloat32Array([INF])]}, {"bad": [null]}]:
		resource.set("sampleValues", invalid)
		if not _matches(resource.get("sampleValues"), values, TYPE_PACKED_FLOAT32_ARRAY):
			return false
	for invalid in [{"bad": [too_many]}, {"bad": [PackedFloat32Array()]}, {"bad": [PackedFloat64Array([NAN])]}]:
		resource.set("sampleTimes", invalid)
		if not _matches(resource.get("sampleTimes"), times, TYPE_PACKED_FLOAT64_ARRAY):
			return false
	return resource.call("invalid_values") == null and resource.call("invalid_times") == null


func _collect_wrappers() -> void:
	var source := "res://scripts/BuildProfileLifetime.cs"
	if ResourceLoader.exists(source):
		var helper := Node.new()
		helper.set_script(load(source))
		for _frame in range(3):
			helper.call("CollectWrappers")
			await process_frame
		helper.free()
	await process_frame


func _probe() -> void:
	var script := load("res://scripts/kotlin_grouped_animation_samples.kt") as Script
	var resource := script.new() as Resource if script and script.can_instantiate() else null
	if resource == null:
		print("GROUPED_ANIMATION_SAMPLES_RESULT failures=1")
		quit(1)
		return
	var value_rows: Array[PackedFloat32Array] = [PackedFloat32Array(), PackedFloat32Array([0, 8, 16])]
	var time_rows: Array[PackedFloat64Array] = [PackedFloat64Array(), PackedFloat64Array([0.25, 1.25, 2.5])]
	var invalid_values: Array[PackedFloat32Array] = [PackedFloat32Array([1, 2])]
	var invalid_times: Array[PackedFloat64Array] = [PackedFloat64Array([1, 1])]
	var values: Dictionary[String, Array] = {"走🎮": value_rows, "repeated": invalid_values}
	var times: Dictionary[String, Array] = {"走🎮": time_rows, "repeated": invalid_times}
	var defaults := _matches(resource.get("sampleValues"), {}, TYPE_PACKED_FLOAT32_ARRAY) \
		and _matches(resource.get("sampleTimes"), {}, TYPE_PACKED_FLOAT64_ARRAY)
	var input_values := values.duplicate(true)
	var input_times := times.duplicate(true)
	var methods := _matches(resource.call("echo_values", input_values), values, TYPE_PACKED_FLOAT32_ARRAY) \
		and _matches(resource.call("echo_times", input_times), times, TYPE_PACKED_FLOAT64_ARRAY)
	resource.set("sampleValues", input_values)
	resource.set("sampleTimes", input_times)
	input_values["走🎮"][1] = PackedFloat32Array()
	input_times["走🎮"][1] = PackedFloat64Array()
	var detached := _matches(resource.get("sampleValues"), values, TYPE_PACKED_FLOAT32_ARRAY) \
		and _matches(resource.get("sampleTimes"), times, TYPE_PACKED_FLOAT64_ARRAY)
	var animation := Animation.new()
	animation.length = 4.0
	var track: bool = resource.call("apply_track", animation, TRACK_PATH, "走🎮", 1) == true \
		and animation.get_track_count() == 1 and animation.track_get_type(0) == Animation.TYPE_VALUE \
		and animation.track_get_path(0) == TRACK_PATH and animation.track_get_key_count(0) == 3
	var sampled := track and is_equal_approx(animation.value_track_interpolate(0, 0.75), 4.0) \
		and is_equal_approx(animation.value_track_interpolate(0, 1.875), 12.0)
	var refused: bool = resource.call("apply_track", animation, TRACK_PATH, "missing", 0) == false \
		and resource.call("apply_track", animation, TRACK_PATH, "走🎮", 0) == false \
		and resource.call("apply_track", animation, TRACK_PATH, "走🎮", -1) == false \
		and resource.call("apply_track", animation, TRACK_PATH, "走🎮", 3) == false \
		and resource.call("apply_track", animation, TRACK_PATH, "repeated", 0) == false \
		and animation.get_track_count() == 1
	var text := _persisted(resource, values, times, "tres")
	var precise_rows: Array[PackedFloat64Array] = [PackedFloat64Array([1.0000000000000002, 1.0000000000000004])]
	var precise_times := times.duplicate()
	precise_times["precision"] = precise_rows
	resource.set("sampleTimes", precise_times)
	var precise := precise_rows[0][0] != 1.0 \
		and _matches(resource.call("echo_times", precise_times), precise_times, TYPE_PACKED_FLOAT64_ARRAY) \
		and _persisted(resource, values, precise_times, "res")
	var valid_rejections := true
	if not OS.get_cmdline_user_args().has("--shared"):
		valid_rejections = _refuses_invalid(resource, values, precise_times)
		print("GROUPED_ANIMATION_SAMPLES_KOTLIN invalid_state_preserved=", valid_rejections)
	var resource_ref: WeakRef = weakref(resource)
	var animation_ref: WeakRef = weakref(animation)
	resource = null
	animation = null
	await _collect_wrappers()
	var released := resource_ref.get_ref() == null and animation_ref.get_ref() == null
	var passed := defaults and methods and detached and sampled and refused and text and precise and released and valid_rejections
	print("GROUPED_ANIMATION_SAMPLES_SHARED defaults=", defaults, " methods=", methods, " detached=", detached,
		" sampled=", sampled, " refused=", refused, " text=", text, " precise_binary=", precise, " released=", released)
	print("GROUPED_ANIMATION_SAMPLES_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
