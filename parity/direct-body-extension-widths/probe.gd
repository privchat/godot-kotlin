extends SceneTree


func _initialize() -> void:
	_probe.call_deferred()


func _observe(body: Object, mask: int, contact: int) -> Array:
	body.call("kotlin_reply", mask, contact)
	return [body.get_collision_layer(), body.get_collision_mask(), body.get_contact_count(),
		body.get_contact_local_shape(4), body.get_contact_collider_shape(7)]


func _probe() -> void:
	var script2d := load("res://scripts/kotlin_direct_body_2d_width.kt") as Script
	var script3d := load("res://scripts/kotlin_direct_body_3d_width.kt") as Script
	var body2d: PhysicsDirectBodyState2D = script2d.new() as PhysicsDirectBodyState2D
	var body3d: PhysicsDirectBodyState3D = script3d.new() as PhysicsDirectBodyState3D
	var csharp := "--csharp" in OS.get_cmdline_user_args()
	var ordinary := true
	var signed := true
	var unsigned := true
	var indices := true
	var recovered := true
	var refused: Array[bool] = []
	for body in [body2d, body3d]:
		ordinary = _observe(body, 3, 9) == [3, 3, 9, 9, 9] and ordinary
		signed = _observe(body, 0, -2147483648) == [0, 0, -2147483648, -2147483648, -2147483648] and signed
		unsigned = _observe(body, 4294967295, 2147483647) == [4294967295, 4294967295, 2147483647, 2147483647, 2147483647] and unsigned
		indices = body.get_contact_local_shape(7) == 0 and body.get_contact_collider_shape(4) == 0 and indices
		if not csharp:
			for value in [-1, 4294967297, -4294967295]:
				refused.append(_observe(body, value, 9) == [0, 0, 9, 9, 9])
			for value in [2147483648, 4294967297, -2147483649, -4294967295]:
				refused.append(_observe(body, 3, value) == [3, 3, 0, 0, 0])
		recovered = _observe(body, 2147483648, 7) == [2147483648, 2147483648, 7, 7, 7] and recovered
	var weak2d: WeakRef = weakref(body2d)
	var weak3d: WeakRef = weakref(body3d)
	body2d.free()
	body3d.free()
	var released := weak2d.get_ref() == null and weak3d.get_ref() == null
	print("DIRECT_BODY_WIDTHS_SHARED ordinary=", ordinary, " signed=", signed, " unsigned=", unsigned,
		" indices=", indices, " recovered=", recovered, " released=", released)
	print("DIRECT_BODY_WIDTHS_REFUSALS ", "typed" if csharp else str(refused))
	var passed := ordinary and signed and unsigned and indices and recovered and released
	passed = passed and (csharp or refused.count(true) == 14)
	print("DIRECT_BODY_WIDTHS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
