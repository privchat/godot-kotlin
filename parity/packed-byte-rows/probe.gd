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
