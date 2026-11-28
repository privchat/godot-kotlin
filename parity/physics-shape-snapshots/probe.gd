extends SceneTree

func _initialize() -> void:
	_probe.call_deferred()

func _probe() -> void:
	var script := load("res://scripts/kotlin_physics_shape_snapshots.kt") as Script
	var fixture := script.new() as Resource if script and script.can_instantiate() else null
	if fixture == null:
		print("PHYSICS_SHAPE_SNAPSHOTS_RESULT failures=1")
		quit(1)
		return
	var body2a := _body_2d(1)
	var body2b := _body_2d(2)
	var body3a := _body_3d(1)
	var body3b := _body_3d(2)
	var params2 := PhysicsShapeQueryParameters2D.new()
	params2.shape = CircleShape2D.new()
	params2.collision_mask = 3
	var params3 := PhysicsShapeQueryParameters3D.new()
	params3.shape = SphereShape3D.new()
	params3.collision_mask = 3
	var result2 := PhysicsIntersectShapeResult2D.new()
	var result3 := PhysicsIntersectShapeResult3D.new()
	result2.max_intersections = 4
	result3.max_intersections = 4
	await physics_frame
	await physics_frame
	var expected2 := _packed([body2a, body2b])
	var expected3 := _packed([body3a, body3b])
	var space2 := root.world_2d.direct_space_state
	var space3 := root.world_3d.direct_space_state
	var first2: Variant = fixture.call("shape_2d", space2, params2, result2, true)
	var first3: Variant = fixture.call("shape_3d", space3, params3, result3, true)
	var exact2: bool = first2 is PackedInt64Array and first2 == expected2 and result2.get_intersection_count() == 2
	var exact3: bool = first3 is PackedInt64Array and first3 == expected3 and result3.get_intersection_count() == 2
	var alive: bool = fixture.call("live_count") == 4

	result2.max_intersections = 1
	result3.max_intersections = 1
	var one2: Variant = fixture.call("shape_2d", space2, params2, result2, false)
	var one3: Variant = fixture.call("shape_3d", space3, params3, result3, false)
	var capacity: bool = _one_of(one2, expected2) and _one_of(one3, expected3)
	var invalid: bool = fixture.call("shape_2d", space2, PhysicsShapeQueryParameters2D.new(), result2, false) == null \
		and fixture.call("shape_3d", space3, PhysicsShapeQueryParameters3D.new(), result3, false) == null
	invalid = invalid and result2.get_intersection_count() == 1 and result3.get_intersection_count() == 1
	params2.exclude = [body2a.get_rid(), body2b.get_rid()]
	params3.exclude = [body3a.get_rid(), body3b.get_rid()]
	var miss2: Variant = fixture.call("shape_2d", space2, params2, result2, false)
	var miss3: Variant = fixture.call("shape_3d", space3, params3, result3, false)
	var excluded: bool = miss2 is PackedInt64Array and miss2.is_empty() and result2.get_intersection_count() == 0 \
		and miss3 is PackedInt64Array and miss3.is_empty() and result3.get_intersection_count() == 0
	var retained := _unchanged(fixture, expected2, expected3)

	body2a.free()
	body2b.free()
	body3a.free()
	body3b.free()
	await physics_frame
	var stale: bool = fixture.call("live_count") == 0 and _unchanged(fixture, expected2, expected3)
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
	var released: bool = ref2.get_ref() == null and ref3.get_ref() == null and _unchanged(fixture, expected2, expected3)
	print("PHYSICS_SHAPE_SNAPSHOTS_SHARED exact_2d=", exact2, " exact_3d=", exact3, " alive=", alive,
		" capacity=", capacity, " invalid=", invalid, " excluded=", excluded, " retained=", retained,
		" stale=", stale, " released=", released)
	var passed := exact2 and exact3 and alive and capacity and invalid and excluded and retained and stale and released
	print("PHYSICS_SHAPE_SNAPSHOTS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)

func _body_2d(layer: int) -> StaticBody2D:
	var body := StaticBody2D.new()
	body.collision_layer = layer
	var collision := CollisionShape2D.new()
	collision.shape = RectangleShape2D.new()
	body.add_child(collision)
	root.add_child(body)
	return body

func _body_3d(layer: int) -> StaticBody3D:
	var body := StaticBody3D.new()
	body.collision_layer = layer
	var collision := CollisionShape3D.new()
	collision.shape = BoxShape3D.new()
	body.add_child(collision)
	root.add_child(body)
	return body

func _packed(bodies: Array) -> PackedInt64Array:
	bodies.sort_custom(func(a, b): return a.get_instance_id() < b.get_instance_id())
	var packed := PackedInt64Array()
	for body in bodies:
		packed.push_back(body.get_instance_id())
		packed.push_back(body.get_rid().get_id())
		packed.push_back(0)
	return packed

func _one_of(value: Variant, expected: PackedInt64Array) -> bool:
	return value is PackedInt64Array and (value == expected.slice(0, 3) or value == expected.slice(3, 6))

func _unchanged(fixture: Resource, expected2: PackedInt64Array, expected3: PackedInt64Array) -> bool:
	return fixture.call("old_2d") == expected2 and fixture.call("old_3d") == expected3
