extends SceneTree


func _initialize() -> void:
	_check.call_deferred()


func _check() -> void:
	var script := load("res://scripts/kotlin_native_integer_widths.kt") as Script
	var fixture := script.new() as Resource if script and script.can_instantiate() else null
	if fixture == null:
		print("NATIVE_INTEGER_WIDTHS fixture=false")
		quit(1)
		return
	var node := Node.new()
	root.add_child(node)
	var id := node.get_instance_id()
	var exact: bool = fixture.call("native_integer_widths", StreamPeerBuffer.new(), node, InputEventKey.new())
	node.free()
	var released := not is_instance_id_valid(id)
	var gain := AudioEffectAmplify.new()
	var exact_float: bool = fixture.call("native_floating_widths", gain, Animation.new())
	var float_refused := true
	if fixture.has_method("reject_finite_float_overflow"):
		float_refused = fixture.call("reject_finite_float_overflow", gain)
		print("NATIVE_FLOAT_WIDTHS_KOTLIN refused=", float_refused)
	var unchanged := gain.volume_db == 0.125
	print("NATIVE_FLOAT_WIDTHS exact=", exact_float, " preserved=", unchanged)
	print("NATIVE_INTEGER_WIDTHS exact_and_refused=", exact, " released=", released)
	quit(0 if exact and released and exact_float and unchanged and float_refused else 1)
