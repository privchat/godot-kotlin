extends SceneTree

const SOURCE := "res://scripts/kotlin_grouped_palettes.kt"


func _initialize() -> void:
	_probe.call_deferred()


func _matches(value: Variant, expected: Dictionary) -> bool:
	if not value is Dictionary or value.get_typed_key_builtin() != TYPE_STRING \
			or value.get_typed_value_builtin() != TYPE_ARRAY or value.size() != expected.size():
		return false
	for name in expected:
		var rows: Variant = value.get(name)
		if not rows is Array or rows.get_typed_builtin() != TYPE_PACKED_COLOR_ARRAY or rows != expected[name]:
			return false
	return true


func _roundtrip(resource: Resource, expected: Dictionary, format: String) -> bool:
	var path := "user://grouped-palettes-%s.%s" % [OS.get_process_id(), format]
	if ResourceSaver.save(resource, path) != OK:
		return false
	var restored := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var removed := DirAccess.remove_absolute(path) == OK
	return removed and restored != null and _matches(restored.get("palettes"), expected)


func _refuses_invalid(resource: Resource, expected: Dictionary) -> bool:
	var many := []
	many.resize(257)
	many.fill(PackedColorArray())
	for value in [
		{"bad": [PackedVector3Array()]}, {"bad": [null]},
		{"bad": [PackedColorArray([Color(INF, 0, 0)])]}, {"bad": many},
	]:
		resource.set("palettes", value)
		if not _matches(resource.get("palettes"), expected):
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
	if resource == null or not resource.has_method("echo_palettes"):
		print("GROUPED_PALETTES_RESULT failures=1")
		quit(1)
		return
	var hdr := PackedColorArray([Color(2.0, 0.25, 0.5, 0.125), Color(0.25, 4.0, 0.5, 1.0)])
	var rows: Array[PackedColorArray] = [hdr, PackedColorArray([Color.RED]), PackedColorArray()]
	var empty: Array[PackedColorArray] = []
	var expected: Dictionary[String, Array] = {"色🎮": rows, "empty": empty}
	var defaults := _matches(resource.get("palettes"), {})
	var input := expected.duplicate(true)
	var methods := _matches(resource.call("echo_palettes", input), expected)
	resource.set("palettes", input)
	input["色🎮"][0] = PackedColorArray([Color.GREEN])
	var detached := _matches(resource.get("palettes"), expected)
	var gradient := Gradient.new()
	var original_offsets := gradient.offsets
	var applied: bool = resource.call("apply_palette", gradient, "色🎮", 0)
	var sampled := applied and gradient.colors == hdr and gradient.offsets == original_offsets \
		and gradient.sample(0) == hdr[0] and gradient.sample(1) == hdr[1]
	var refusal: bool = resource.call("apply_palette", gradient, "missing", 0) == false \
		and resource.call("apply_palette", gradient, "色🎮", 1) == false \
		and resource.call("apply_palette", gradient, "色🎮", 2) == false and gradient.colors == hdr
	var text := _roundtrip(resource, expected, "tres")
	var binary := _roundtrip(resource, expected, "res")
	var checks := true
	if not OS.get_cmdline_user_args().has("--shared"):
		checks = _refuses_invalid(resource, expected)
		print("GROUPED_PALETTES_KOTLIN invalid_state_preserved=", checks)
	var resource_ref: WeakRef = weakref(resource)
	var gradient_ref: WeakRef = weakref(gradient)
	resource = null
	gradient = null
	await _collect_wrappers()
	var cleaned := resource_ref.get_ref() == null and gradient_ref.get_ref() == null
	var passed := defaults and methods and detached and sampled and refusal and text and binary and cleaned and checks
	print("GROUPED_PALETTES_SHARED defaults=", defaults, " methods=", methods, " detached=", detached,
		" sampled=", sampled, " refusal=", refusal, " text=", text, " binary=", binary, " cleanup=", cleaned)
	print("GROUPED_PALETTES_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
