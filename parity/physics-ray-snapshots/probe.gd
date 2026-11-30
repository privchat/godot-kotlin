extends SceneTree

func _initialize() -> void:
	_probe.call_deferred()

func _probe() -> void:
	var script := load("res://scripts/kotlin_physics_ray_snapshots.kt") as Script
	var fixture := script.new() as Resource if script and script.can_instantiate() else null
	if fixture == null:
		print("PHYSICS_RAY_SNAPSHOTS_RESULT failures=1")
		quit(1)
		return
	var body2 := StaticBody2D.new()
	var collision2 := CollisionShape2D.new()
	var shape2 := RectangleShape2D.new()
	shape2.size = Vector2(2, 2)
	collision2.shape = shape2
	body2.add_child(collision2)
	root.add_child(body2)
	var body3 := StaticBody3D.new()
	var collision3 := CollisionShape3D.new()
	var shape3 := BoxShape3D.new()
	shape3.size = Vector3(2, 2, 2)
	collision3.shape = shape3
	body3.add_child(collision3)
	root.add_child(body3)
	await physics_frame
	await physics_frame

	var space2 := root.world_2d.direct_space_state
	var space3 := root.world_3d.direct_space_state
	var params2 := PhysicsRayQueryParameters2D.create(Vector2(-4, 0), Vector2(4, 0))
	var params3 := PhysicsRayQueryParameters3D.create(Vector3(-4, 0, 0), Vector3(4, 0, 0))
	var widths: bool = fixture.call("physics_integer_widths", body2, body3, params2, params3,
		body2.get_shape_owners()[0], body3.get_shape_owners()[0])
	print("PHYSICS_INTEGER_WIDTHS valid_and_refused_without_mutation=", widths)
	var result2 := PhysicsIntersectRayResult2D.new()
	var result3 := PhysicsIntersectRayResult3D.new()
	var expected2 := PackedInt64Array([body2.get_instance_id(), body2.get_rid().get_id(), 0])
	var expected3 := PackedInt64Array([body3.get_instance_id(), body3.get_rid().get_id(), 0, -1])
	var first2: Variant = fixture.call("ray_2d", space2, params2, result2, true)
	var first3: Variant = fixture.call("ray_3d", space3, params3, result3, true)
	var exact2: bool = first2 == expected2 and result2.get_position().is_equal_approx(Vector2(-1, 0)) \
		and result2.get_normal().is_equal_approx(Vector2.LEFT)
	var exact3: bool = first3 == expected3 and result3.get_position().is_equal_approx(Vector3(-1, 0, 0)) \
		and result3.get_normal().is_equal_approx(Vector3.LEFT) and result3.get_collider_face_index() == -1
	var alive: bool = fixture.call("live_count") == 2
	var invalid: bool = fixture.call("ray_2d", space2, PhysicsRayQueryParameters2D.new(), result2, false) == null \
		and fixture.call("ray_3d", space3, PhysicsRayQueryParameters3D.new(), result3, false) == null
	var non_finite2 := PhysicsRayQueryParameters2D.create(Vector2(INF, 0), Vector2.ZERO)
	var non_finite3 := PhysicsRayQueryParameters3D.create(Vector3.ZERO, Vector3(0, NAN, 0))
	invalid = invalid and fixture.call("ray_2d", space2, non_finite2, result2, false) == null \
		and fixture.call("ray_3d", space3, non_finite3, result3, false) == null \
		and result2.get_position().is_equal_approx(Vector2(-1, 0)) \
		and result3.get_position().is_equal_approx(Vector3(-1, 0, 0))

	params2.from = Vector2(4, 0)
	params2.to = Vector2(-4, 0)
	params3.from = Vector3(4, 0, 0)
	params3.to = Vector3(-4, 0, 0)
	var second2: Variant = fixture.call("ray_2d", space2, params2, result2, false)
	var second3: Variant = fixture.call("ray_3d", space3, params3, result3, false)
	var reused: bool = second2 == expected2 and second3 == expected3 \
		and result2.get_position().is_equal_approx(Vector2(1, 0)) and result2.get_normal().is_equal_approx(Vector2.RIGHT) \
		and result3.get_position().is_equal_approx(Vector3(1, 0, 0)) and result3.get_normal().is_equal_approx(Vector3.RIGHT)
	params2.exclude = [body2.get_rid()]
	params3.exclude = [body3.get_rid()]
	var missed: bool = fixture.call("ray_2d", space2, params2, result2, false) == null \
		and fixture.call("ray_3d", space3, params3, result3, false) == null
	var preserved := _unchanged(fixture, expected2, expected3)

	body2.free()
	body3.free()
	await physics_frame
	var stale: bool = fixture.call("live_count") == 0 and _unchanged(fixture, expected2, expected3)
	var buffer2: WeakRef = weakref(result2)
	var buffer3: WeakRef = weakref(result3)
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
	var released: bool = buffer2.get_ref() == null and buffer3.get_ref() == null and _unchanged(fixture, expected2, expected3)
	print("PHYSICS_RAY_SNAPSHOTS_SHARED exact_2d=", exact2, " exact_3d=", exact3, " alive=", alive, " invalid=", invalid,
		" reused=", reused, " missed=", missed, " preserved=", preserved, " stale=", stale, " released=", released)
	var passed := widths and exact2 and exact3 and alive and invalid and reused and missed and preserved and stale and released
	print("PHYSICS_RAY_SNAPSHOTS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)

func _unchanged(fixture: Resource, expected2: PackedInt64Array, expected3: PackedInt64Array) -> bool:
	var position2: Vector2 = fixture.call("position_2d")
	var normal2: Vector2 = fixture.call("normal_2d")
	var position3: Vector3 = fixture.call("position_3d")
	var normal3: Vector3 = fixture.call("normal_3d")
	return fixture.call("old_2d") == expected2 and fixture.call("old_3d") == expected3 \
		and position2.is_equal_approx(Vector2(-1, 0)) and normal2.is_equal_approx(Vector2.LEFT) \
		and position3.is_equal_approx(Vector3(-1, 0, 0)) and normal3.is_equal_approx(Vector3.LEFT)
