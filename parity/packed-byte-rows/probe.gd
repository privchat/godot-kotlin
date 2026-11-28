extends SceneTree

func _initialize() -> void:
	_probe.call_deferred()

func _typed(value: Variant) -> bool:
	return value is Array and value.get_typed_builtin() == TYPE_PACKED_BYTE_ARRAY

func _round_trip(resource: Resource, expected: Array, extension: String) -> bool:
	var path := "user://gltf-buffers-%d.%s" % [OS.get_process_id(), extension]
	if ResourceSaver.save(resource, path) != OK:
		return false
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var removed := DirAccess.remove_absolute(path) == OK
	if not removed or loaded == null:
		return false
	var restored: Variant = loaded.get("chunks")
	return _typed(restored) and restored == expected

func _probe() -> void:
	var script := load("res://scripts/kotlin_packed_byte_rows.kt") as Script
	var resource := script.new() as Resource if script and script.can_instantiate() else null
	if resource == null:
		print("PACKED_BYTE_ROWS_RESULT failures=1 cause=mount")
		quit(1)
		return
	var expected: Array[PackedByteArray] = [PackedByteArray([0, 127, 128, 255]), PackedByteArray(), PackedByteArray([16, 5])]
	var input := expected.duplicate()
	var reflected: Variant = resource.call("echo_chunks", input)
	var exact: bool = _typed(reflected) and reflected == expected
	resource.set("chunks", reflected)
	input[0] = PackedByteArray([8])
	var detached: bool = reflected == expected and resource.get("chunks") == expected
	var state := GLTFState.new()
	resource.call("apply_chunks", state)
	var consumed := _typed(state.get_buffers()) and state.get_buffers() == expected
	var binary := _round_trip(resource, expected, "res")
	var text := _round_trip(resource, expected, "tres")
	print("PACKED_BYTE_ROWS_SHARED exact=", exact, " detached=", detached, " consumed=", consumed,
		" binary=", binary, " text=", text)
	var passed: bool = exact and detached and consumed and binary and text
	passed = _check_named_chunks(resource, state) and passed
	if not "--shared-packed-byte-reference" in OS.get_cmdline_user_args():
		var target_lifetime: WeakRef = weakref(state)
		state = null
		passed = _check_kotlin(resource, expected, target_lifetime.get_ref() == null) and passed
	print("PACKED_BYTE_ROWS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)

func _check_kotlin(resource: Resource, expected: Array, target_freed: bool) -> bool:
	var initial: Variant = resource.property_get_revert("chunks")
	var defaults: bool = _typed(initial) and initial.is_empty()
	var snapshot: Variant = resource.get("chunks")
	snapshot[0] = PackedByteArray()
	var property_detached: bool = resource.get("chunks") == expected
	var large := PackedByteArray()
	large.resize(32768)
	large[32767] = 255
	var limit: Array[PackedByteArray] = [large, large]
	var too_large: Array[PackedByteArray] = [large, large, PackedByteArray([0])]
	var too_many: Array[PackedByteArray] = []
	too_many.resize(257)
	too_many.fill(PackedByteArray())
	var wrong_kind: Array[PackedInt32Array] = [PackedInt32Array([1])]
	var wrong_rows: Array[Array] = [[0, 255]]
	var malformed := [[expected[0]], wrong_kind, wrong_rows, too_large, too_many]
	var refused := true
	for bad: Array in malformed:
		refused = resource.callv("echo_chunks", [bad]) == null and refused
		resource.set("chunks", bad)
		refused = refused and resource.get("chunks") == expected
	var accepted: Variant = resource.call("echo_chunks", limit)
	var bounds: bool = _typed(accepted) and accepted == limit
	var rejected_return: bool = resource.call("oversized_chunks") == null
	var empty: Array[PackedByteArray] = []
	resource.set("chunks", empty)
	var cleared: Variant = resource.get("chunks")
	var cleared_typed: bool = _typed(cleared) and cleared.is_empty()
	print("PACKED_BYTE_ROWS_KOTLIN defaults=", defaults, " property_detached=", property_detached,
		" refused=", refused, " bounds=", bounds, " rejected_return=", rejected_return,
		" cleared=", cleared_typed, " target_freed=", target_freed)
	return defaults and property_detached and refused and bounds and rejected_return and cleared_typed and target_freed


func _named_shape(value: Variant) -> bool:
	return value is Dictionary and value.get_typed_key_builtin() == TYPE_STRING \
		and value.get_typed_value_builtin() == TYPE_PACKED_BYTE_ARRAY

func _named_round_trip(resource: Resource, expected: Dictionary, extension: String) -> bool:
	var path := "user://gltf-named-buffers-%d.%s" % [OS.get_process_id(), extension]
	if ResourceSaver.save(resource, path) != OK:
		return false
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var removed := DirAccess.remove_absolute(path) == OK
	if not removed or loaded == null:
		return false
	var stored: Variant = loaded.get("chunksByName")
	return _named_shape(stored) and stored == expected

func _check_named_chunks(resource: Resource, target: GLTFState) -> bool:
	var expected: Dictionary[String, PackedByteArray] = {
		"mesh": PackedByteArray([255, 0, 128]), "纹理🎮": PackedByteArray([1, 127, 255]), "empty": PackedByteArray(),
	}
	var input := expected.duplicate()
	var output: Variant = resource.call("echo_named_chunks", input)
	var exact: bool = _named_shape(output) and output == expected
	resource.set("chunksByName", output)
	input["mesh"] = PackedByteArray([4])
	var detached: bool = output == expected and resource.get("chunksByName") == expected
	if output is Dictionary:
		output["纹理🎮"] = PackedByteArray([90])
		detached = detached and resource.get("chunksByName") == expected
	var order: Array[String] = ["纹理🎮", "empty", "mesh"]
	var ordered: Array[PackedByteArray] = [expected["纹理🎮"], expected["empty"], expected["mesh"]]
	var consumed: bool = resource.call("apply_named_chunks", target, order) == true and target.get_buffers() == ordered
	var missing: Array[String] = ["mesh", "missing"]
	var duplicate: Array[String] = ["mesh", "mesh"]
	var refused_selection: bool = resource.call("apply_named_chunks", target, missing) == false \
		and resource.call("apply_named_chunks", target, duplicate) == false and target.get_buffers() == ordered
	var binary := _named_round_trip(resource, expected, "res")
	var text := _named_round_trip(resource, expected, "tres")
	print("PACKED_BYTE_MAP_SHARED exact=", exact, " detached=", detached, " consumed=", consumed,
		" refused_selection=", refused_selection, " binary=", binary, " text=", text)
	var passed: bool = exact and detached and consumed and refused_selection and binary and text
	if not "--shared-packed-byte-reference" in OS.get_cmdline_user_args():
		passed = _check_named_kotlin(resource, expected) and passed
	return passed

func _check_named_kotlin(resource: Resource, expected: Dictionary) -> bool:
	var initial: Variant = resource.property_get_revert("chunksByName")
	var defaults: bool = _named_shape(initial) and initial.is_empty()
	var large := PackedByteArray()
	large.resize(32768)
	large[32767] = 255
	var edge := {"a": large, "b": large}
	var too_large := {"a": large, "b": large, "c": PackedByteArray([0])}
	var too_many := {}
	for index in range(257):
		too_many[str(index)] = PackedByteArray()
	var inputs := [
		{&"mesh": PackedByteArray([1])}, {"mesh": PackedInt32Array([0, 255])}, {"mesh": null},
		too_large, too_many, {"a".repeat(257): PackedByteArray()},
	]
	var refused := true
	for value: Dictionary in inputs:
		refused = resource.callv("echo_named_chunks", [value]) == null and refused
		resource.set("chunksByName", value)
		refused = refused and resource.get("chunksByName") == expected
	var accepted: Variant = resource.call("echo_named_chunks", edge)
	var bounded: bool = _named_shape(accepted) and accepted == edge
	var rejected_return: bool = resource.call("oversized_named_chunks") == null
	resource.set("chunksByName", {})
	var cleared: Variant = resource.get("chunksByName")
	var empty: bool = _named_shape(cleared) and cleared.is_empty()
	print("PACKED_BYTE_MAP_KOTLIN defaults=", defaults, " refused=", refused, " bounded=", bounded,
		" rejected_return=", rejected_return, " cleared=", empty)
	return defaults and refused and bounded and rejected_return and empty
