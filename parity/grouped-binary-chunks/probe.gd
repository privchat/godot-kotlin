extends SceneTree

const SOURCE := "res://scripts/kotlin_grouped_binary_chunks.kt"


func _initialize() -> void:
	_probe.call_deferred()


func _matches(value: Variant, expected: Dictionary) -> bool:
	if not value is Dictionary or value.get_typed_key_builtin() != TYPE_STRING \
			or value.get_typed_value_builtin() != TYPE_ARRAY or value.size() != expected.size():
		return false
	for name in expected:
		var rows: Variant = value.get(name)
		if not rows is Array or rows.get_typed_builtin() != TYPE_PACKED_BYTE_ARRAY or rows != expected[name]:
			return false
	return true


func _roundtrip(resource: Resource, expected: Dictionary, format: String) -> bool:
	var path := "user://grouped-binary-chunks-%s.%s" % [OS.get_process_id(), format]
	if ResourceSaver.save(resource, path) != OK:
		return false
	var restored := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var removed := DirAccess.remove_absolute(path) == OK
	return removed and restored != null and _matches(restored.get("groups"), expected)


func _refuses_invalid(resource: Resource, expected: Dictionary) -> bool:
	var max_row := PackedByteArray()
	max_row.resize(32768)
	max_row.fill(255)
	var maximum: Array[PackedByteArray] = [max_row, max_row]
	var limit: Dictionary[String, Array] = {"capacity": maximum}
	if not _matches(resource.call("echo_groups", limit), limit):
		return false
	var too_many := []
	too_many.resize(257)
	too_many.fill(PackedByteArray())
	for invalid in [
		{"bad": [PackedInt32Array()]}, {"bad": [null]},
		{"a": maximum, "b": [PackedByteArray([1])]}, {"bad": too_many},
	]:
		resource.set("groups", invalid)
		if not _matches(resource.get("groups"), expected):
			return false
	return true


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
	var script := load(SOURCE) as Script
	var resource := script.new() as Resource if script and script.can_instantiate() else null
	if resource == null or not resource.has_method("echo_groups"):
		print("GROUPED_BINARY_CHUNKS_RESULT failures=1")
		quit(1)
		return
	var vertex_bytes := PackedByteArray([0, 127, 128, 255])
	var index_bytes := PackedByteArray([255, 128, 127, 0])
	var rows: Array[PackedByteArray] = [vertex_bytes, index_bytes, PackedByteArray()]
	var empty: Array[PackedByteArray] = []
	var expected: Dictionary[String, Array] = {"网格🎮": rows, "empty": empty}
	var defaults := _matches(resource.get("groups"), {})
	var input := expected.duplicate(true)
	var methods := _matches(resource.call("echo_groups", input), expected)
	resource.set("groups", input)
	input["网格🎮"][0] = PackedByteArray([17])
	var detached := _matches(resource.get("groups"), expected)
	var state := GLTFState.new()
	var applied: bool = resource.call("apply_group", state, "网格🎮") == true and state.get_buffers() == rows
	var refused: bool = resource.call("apply_group", state, "missing") == false and state.get_buffers() == rows
	var cleared: bool = resource.call("apply_group", state, "empty") == true and state.get_buffers().is_empty()
	var text := _roundtrip(resource, expected, "tres")
	var binary := _roundtrip(resource, expected, "res")
	var checks := true
	if not OS.get_cmdline_user_args().has("--shared"):
		checks = _refuses_invalid(resource, expected)
		print("GROUPED_BINARY_CHUNKS_KOTLIN invalid_state_preserved=", checks)
	var resource_ref: WeakRef = weakref(resource)
	var state_ref: WeakRef = weakref(state)
	resource = null
	state = null
	await _collect_wrappers()
	var cleaned := resource_ref.get_ref() == null and state_ref.get_ref() == null
	var passed := defaults and methods and detached and applied and refused and cleared and text and binary and cleaned and checks
	print("GROUPED_BINARY_CHUNKS_SHARED defaults=", defaults, " methods=", methods, " detached=", detached,
		" applied=", applied, " refused=", refused, " cleared=", cleared, " text=", text, " binary=", binary, " cleanup=", cleaned)
	print("GROUPED_BINARY_CHUNKS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
