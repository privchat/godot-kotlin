extends SceneTree

const PATH := NodePath("Actor:position:x")

func _initialize() -> void:
	_probe.call_deferred()

func _typed(value: Variant, kind: int) -> bool:
	return value is Dictionary and value.get_typed_key_builtin() == TYPE_STRING and value.get_typed_value_builtin() == kind

func _metadata(resource: Resource, property: StringName, kind: int) -> bool:
	return resource.get_property_list().any(func(info: Dictionary):
		return info.name == property and info.type == TYPE_DICTIONARY and info.hint == PROPERTY_HINT_TYPE_STRING \
			and info.hint_string in ["%d:;%d:" % [TYPE_STRING, kind], "%d/0:;%d/0:" % [TYPE_STRING, kind]] \
			and (info.usage & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR))

func _round_trip(resource: Resource, values: Dictionary, times: Dictionary, extension: String) -> bool:
	var path := "user://named-animation-samples-%d.%s" % [OS.get_process_id(), extension]
	if ResourceSaver.save(resource, path) != OK:
		return false
	var copy := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var removed := DirAccess.remove_absolute(path) == OK
	if not removed or copy == null:
		return false
	var vs: Variant = copy.get("sampleValues")
	var ts: Variant = copy.get("sampleTimes")
	return _typed(vs, TYPE_PACKED_FLOAT32_ARRAY) and vs == values and _typed(ts, TYPE_PACKED_FLOAT64_ARRAY) and ts == times

func _probe() -> void:
	var script := load("res://scripts/kotlin_named_animation_samples.kt") as Script
	var resource := script.new() as Resource if script and script.can_instantiate() else null
	if resource == null:
		print("NAMED_ANIMATION_SAMPLES_RESULT failures=1")
		quit(1)
		return
	var values: Dictionary[String, PackedFloat32Array] = {
		"走🎮": PackedFloat32Array([0.0, 8.0, 16.0]),
		"repeated": PackedFloat32Array([1.0, 2.0]),
		"outside": PackedFloat32Array([1.0, 3.0]),
		"mismatch": PackedFloat32Array([1.0]),
		"empty": PackedFloat32Array(),
	}
	var times: Dictionary[String, PackedFloat64Array] = {
		"走🎮": PackedFloat64Array([0.25, 1.25, 2.5]),
		"repeated": PackedFloat64Array([1.0, 1.0]),
		"outside": PackedFloat64Array([0.0, 99.0]),
		"mismatch": PackedFloat64Array([1.0, 2.0]),
		"empty": PackedFloat64Array(),
	}
	var initial_values: Variant = resource.get("sampleValues")
	var initial_times: Variant = resource.get("sampleTimes")
	var defaults: bool = _typed(initial_values, TYPE_PACKED_FLOAT32_ARRAY) and initial_values.is_empty() \
		and _typed(initial_times, TYPE_PACKED_FLOAT64_ARRAY) and initial_times.is_empty()
	var metadata := _metadata(resource, &"sampleValues", TYPE_PACKED_FLOAT32_ARRAY) \
		and _metadata(resource, &"sampleTimes", TYPE_PACKED_FLOAT64_ARRAY)
	var input_values := values.duplicate()
	var input_times := times.duplicate()
	var output_values: Variant = resource.call("echo_values", input_values)
	var output_times: Variant = resource.call("echo_times", input_times)
	var exact: bool = _typed(output_values, TYPE_PACKED_FLOAT32_ARRAY) and output_values == values \
		and _typed(output_times, TYPE_PACKED_FLOAT64_ARRAY) and output_times == times
	resource.set("sampleValues", output_values)
	resource.set("sampleTimes", output_times)
	input_values["走🎮"] = PackedFloat32Array()
	input_times["走🎮"] = PackedFloat64Array()
	var detached: bool = output_values == values and output_times == times
	output_values["repeated"] = PackedFloat32Array()
	output_times["repeated"] = PackedFloat64Array()
	detached = detached and resource.get("sampleValues") == values and resource.get("sampleTimes") == times

	var animation := Animation.new()
	animation.length = 4.0
	var track: bool = resource.call("apply_track", animation, PATH, "走🎮") == true \
		and animation.get_track_count() == 1 and animation.track_get_type(0) == Animation.TYPE_VALUE \
		and animation.track_get_path(0) == PATH and animation.track_get_key_count(0) == 3
	for i in range(animation.track_get_key_count(0)) if track else []:
		track = track and animation.track_get_key_time(0, i) == times["走🎮"][i] \
			and animation.track_get_key_value(0, i) == values["走🎮"][i]
	var sampled: bool = track and is_equal_approx(animation.value_track_interpolate(0, 0.75), 4.0) \
		and is_equal_approx(animation.value_track_interpolate(0, 1.875), 12.0)
	var refused_selection := true
	for name in ["missing", "mismatch", "repeated", "outside", "empty"]:
		refused_selection = refused_selection and resource.call("apply_track", animation, PATH, name) == false
	refused_selection = refused_selection and animation.get_track_count() == 1 and animation.track_get_key_count(0) == 3
	var binary := _round_trip(resource, values, times, "res")
	var text := _round_trip(resource, values, times, "tres")
	var precise := times.duplicate()
	precise["precision"] = PackedFloat64Array([1.0000000000000002, 1.0000000000000004])
	var precise_echo: Variant = resource.call("echo_times", precise)
	resource.set("sampleTimes", precise)
	var precision: bool = _typed(precise_echo, TYPE_PACKED_FLOAT64_ARRAY) and precise_echo == precise \
		and precise["precision"][0] != 1.0 and _round_trip(resource, values, precise, "res")
	resource.set("sampleTimes", times)

	var weak: WeakRef = weakref(animation)
	animation = null
	if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
		var gc := Node.new()
		gc.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _frame in range(3):
			gc.call("CollectWrappers")
			await process_frame
		gc.free()
	await process_frame
	var released := weak.get_ref() == null
	print("NAMED_ANIMATION_SAMPLES_SHARED defaults=", defaults, " metadata=", metadata, " exact=", exact,
		" detached=", detached, " track=", track, " sampled=", sampled, " refused_selection=", refused_selection,
		" binary=", binary, " text=", text, " precision=", precision, " released=", released)
	var passed: bool = defaults and metadata and exact and detached and track and sampled and refused_selection \
		and binary and text and precision and released
	if not "--shared" in OS.get_cmdline_user_args():
		passed = _limits(resource, values, times) and passed
	print("NAMED_ANIMATION_SAMPLES_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)

func _limits(resource: Resource, values: Dictionary, times: Dictionary) -> bool:
	var values_max := PackedFloat32Array()
	values_max.resize(16384)
	var times_max := PackedFloat64Array()
	times_max.resize(8192)
	var key := "🎮".repeat(256)
	var max_vs: Variant = resource.callv("echo_values", [{key: values_max}])
	var max_ts: Variant = resource.callv("echo_times", [{key: times_max}])
	var limits: bool = _typed(max_vs, TYPE_PACKED_FLOAT32_ARRAY) and max_vs[key] == values_max \
		and _typed(max_ts, TYPE_PACKED_FLOAT64_ARRAY) and max_ts[key] == times_max
	var malformed_vs := [
		{&"row": values_max}, {"row": PackedFloat64Array([1.0])}, {"row": [1.0]}, {"row": null},
		{"row": PackedFloat32Array([INF])}, {"row": values_max, "extra": PackedFloat32Array([0.0])},
	]
	var malformed_ts := [
		{&"row": times_max}, {"row": PackedFloat32Array([1.0])}, {"row": [1.0]}, {"row": null},
		{"row": PackedFloat64Array([NAN])}, {"row": times_max, "extra": PackedFloat64Array([0.0])},
	]
	var refused := true
	for invalid: Dictionary in malformed_vs:
		refused = resource.callv("echo_values", [invalid]) == null and refused
		resource.set("sampleValues", invalid)
		refused = refused and resource.get("sampleValues") == values
	for invalid: Dictionary in malformed_ts:
		refused = resource.callv("echo_times", [invalid]) == null and refused
		resource.set("sampleTimes", invalid)
		refused = refused and resource.get("sampleTimes") == times
	var output_refused: bool = resource.call("invalid_values") == null and resource.call("invalid_times") == null
	var reverted: bool = _typed(resource.property_get_revert(&"sampleValues"), TYPE_PACKED_FLOAT32_ARRAY) \
		and _typed(resource.property_get_revert(&"sampleTimes"), TYPE_PACKED_FLOAT64_ARRAY)
	resource.set("sampleValues", {})
	resource.set("sampleTimes", {})
	var cleared: bool = _typed(resource.get("sampleValues"), TYPE_PACKED_FLOAT32_ARRAY) and resource.get("sampleValues").is_empty() \
		and _typed(resource.get("sampleTimes"), TYPE_PACKED_FLOAT64_ARRAY) and resource.get("sampleTimes").is_empty()
	print("NAMED_ANIMATION_SAMPLES_KOTLIN limits=", limits, " refused=", refused, " output_refused=", output_refused,
		" reverted=", reverted, " cleared=", cleared)
	return limits and refused and output_refused and reverted and cleared
