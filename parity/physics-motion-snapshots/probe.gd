extends SceneTree

const CLEAR := [1.0, 1.0, 0.0]

func _initialize() -> void:
	_probe.call_deferred()

func _probe() -> void:
	var script := load("res://scripts/kotlin_physics_motion_snapshots.kt") as Script
	var fixture := script.new() as Resource if script and script.can_instantiate() else null
	if fixture == null:
		print("PHYSICS_MOTION_SNAPSHOTS_RESULT failures=1")
		quit(1)
		return
	var body2 := _body_2d()
	var body3 := _body_3d()
	var shape2 := CircleShape2D.new()
	shape2.radius = 0.5
	var shape3 := SphereShape3D.new()
	shape3.radius = 0.5
	var params2 := PhysicsShapeQueryParameters2D.new()
	params2.shape = shape2
	params2.motion = Vector2(8, 0)
	var params3 := PhysicsShapeQueryParameters3D.new()
	params3.shape = shape3
	params3.motion = Vector3(8, 0, 0)
	var result2 := PhysicsCastMotionResult2D.new()
	var result3 := PhysicsCastMotionResult3D.new()
	await physics_frame
	await physics_frame
	var space2 := root.world_2d.direct_space_state
	var space3 := root.world_3d.direct_space_state
	var first2: Variant = fixture.call("motion_2d", space2, params2, result2, true)
	var first3: Variant = fixture.call("motion_3d", space3, params3, result3, true)
	var exact2 := _blocked(first2, result2.get_safe_fraction(), result2.get_unsafe_fraction())
	var exact3 := _blocked(first3, result3.get_safe_fraction(), result3.get_unsafe_fraction())
	var invalid_shape: bool = fixture.call("motion_2d", space2, PhysicsShapeQueryParameters2D.new(), result2, false) == null \
		and fixture.call("motion_3d", space3, PhysicsShapeQueryParameters3D.new(), result3, false) == null
	params2.motion = Vector2(NAN, 0)
	params3.motion = Vector3(8, INF, 0)
	var invalid_motion: bool = fixture.call("motion_2d", space2, params2, result2, false) == null \
		and fixture.call("motion_3d", space3, params3, result3, false) == null
	var untouched := exact2 and exact3 and _blocked(first2, result2.get_safe_fraction(), result2.get_unsafe_fraction()) \
		and _blocked(first3, result3.get_safe_fraction(), result3.get_unsafe_fraction())
	params2.motion = Vector2(8, 0)
	params3.motion = Vector3(8, 0, 0)
	params2.exclude = [body2.get_rid()]
	params3.exclude = [body3.get_rid()]
	var clear2: Variant = fixture.call("motion_2d", space2, params2, result2, false)
	var clear3: Variant = fixture.call("motion_3d", space3, params3, result3, false)
	var cleared := _clear(clear2, result2.get_safe_fraction(), result2.get_unsafe_fraction()) \
		and _clear(clear3, result3.get_safe_fraction(), result3.get_unsafe_fraction())
	var retained := _unchanged(fixture, first2, first3)

	body2.free()
	body3.free()
	var ref2: WeakRef = weakref(result2)
	var ref3: WeakRef = weakref(result3)
	result2 = null
	result3 = null
	if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
		var gc := Node.new()
		gc.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _frame in range(3):
			gc.call("CollectWrappers")
			await process_frame
		gc.free()
	await process_frame
	var released := ref2.get_ref() == null and ref3.get_ref() == null and _unchanged(fixture, first2, first3)
	print("PHYSICS_MOTION_SNAPSHOTS_SHARED exact_2d=", exact2, " exact_3d=", exact3,
		" invalid_shape=", invalid_shape, " invalid_motion=", invalid_motion, " untouched=", untouched,
		" cleared=", cleared, " retained=", retained, " released=", released)
	var passed := exact2 and exact3 and invalid_shape and invalid_motion and untouched and cleared and retained and released
	print("PHYSICS_MOTION_SNAPSHOTS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)

func _body_2d() -> StaticBody2D:
	var body := StaticBody2D.new()
	body.position.x = 4
	var collision := CollisionShape2D.new()
	var shape := RectangleShape2D.new()
	shape.size = Vector2.ONE
	collision.shape = shape
	body.add_child(collision)
	root.add_child(body)
	return body

func _body_3d() -> StaticBody3D:
	var body := StaticBody3D.new()
	body.position.x = 4
	var collision := CollisionShape3D.new()
	collision.shape = BoxShape3D.new()
	body.add_child(collision)
	root.add_child(body)
	return body

func _blocked(value: Variant, safe: float, unsafe: float) -> bool:
	return value is PackedFloat64Array and value.size() == 3 and value[0] == safe and value[1] == unsafe \
		and value[2] == 1 and safe > 0.30 and unsafe < 0.45 and safe <= unsafe

func _clear(value: Variant, safe: float, unsafe: float) -> bool:
	return value is PackedFloat64Array and value == PackedFloat64Array(CLEAR) and safe == 1 and unsafe == 1

func _unchanged(fixture: Resource, expected2: Variant, expected3: Variant) -> bool:
	return fixture.call("old_2d") == expected2 and fixture.call("old_3d") == expected3
