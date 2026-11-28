extends SceneTree

func _initialize() -> void:
	_probe.call_deferred()

func _probe() -> void:
	var script := load("res://scripts/kotlin_physics_contact_snapshots.kt") as Script
	var fixture := script.new() as Resource if script and script.can_instantiate() else null
	if fixture == null:
		print("PHYSICS_CONTACT_SNAPSHOTS_RESULT failures=1")
		quit(1)
		return
	var body2 := _body_2d()
	var body3 := _body_3d()
	var point2 := PhysicsPointQueryParameters2D.new()
	point2.position = Vector2(4, 0)
	var point3 := PhysicsPointQueryParameters3D.new()
	point3.position = Vector3(4, 0, 0)
	var shape2 := CircleShape2D.new()
	shape2.radius = 0.5
	var shape3 := SphereShape3D.new()
	shape3.radius = 0.5
	var params2 := PhysicsShapeQueryParameters2D.new()
	params2.shape = shape2
	params2.transform = Transform2D(0, Vector2(4.75, 0))
	var params3 := PhysicsShapeQueryParameters3D.new()
	params3.shape = shape3
	params3.transform = Transform3D(Basis.IDENTITY, Vector3(4.75, 0, 0))
	var points2 := PhysicsIntersectPointResult2D.new()
	var points3 := PhysicsIntersectPointResult3D.new()
	var pairs2 := PhysicsCollideShapeResult2D.new()
	var pairs3 := PhysicsCollideShapeResult3D.new()
	var rest2 := PhysicsGetRestInfoResult2D.new()
	var rest3 := PhysicsGetRestInfoResult3D.new()
	points2.max_intersections = 1
	points3.max_intersections = 1
	pairs2.max_collisions = 1
	pairs3.max_collisions = 1
	await physics_frame
	await physics_frame
	var space2 := root.world_2d.direct_space_state
	var space3 := root.world_3d.direct_space_state
	var id2 := PackedInt64Array([body2.get_instance_id(), body2.get_rid().get_id(), 0])
	var id3 := PackedInt64Array([body3.get_instance_id(), body3.get_rid().get_id(), 0])
	var p2: Variant = fixture.call("point_2d", space2, point2, points2, true)
	var p3: Variant = fixture.call("point_3d", space3, point3, points3, true)
	var contacts2: Variant = fixture.call("pairs_2d", space2, params2, pairs2, true)
	var contacts3: Variant = fixture.call("pairs_3d", space3, params3, pairs3, true)
	var r2: Variant = fixture.call("rest_2d", space2, params2, rest2, true)
	var r3: Variant = fixture.call("rest_3d", space3, params3, rest3, true)
	var geo2 := _xy(rest2.point) + _xy(rest2.normal) + _xy(rest2.collider_velocity)
	var geo3 := _xyz(rest3.point) + _xyz(rest3.normal) + _xyz(rest3.collider_velocity)
	var point_2d: bool = p2 == id2 and points2.get_intersection_count() == 1
	var point_3d: bool = p3 == id3 and points3.get_intersection_count() == 1
	var pairs_2d: bool = pairs2.get_collision_count() == 1 and contacts2 == (
		_xy(pairs2.get_point_on_queried_shape(0)) + _xy(pairs2.get_point_on_colliding_shape(0)))
	var pairs_3d: bool = pairs3.get_collision_count() == 1 and contacts3 == (
		_xyz(pairs3.get_point_on_queried_shape(0)) + _xyz(pairs3.get_point_on_colliding_shape(0)))
	var rest_2d: bool = r2 == id2 and fixture.call("old_geometry_2d") == geo2 and rest2.normal.x > 0.99
	var rest_3d: bool = r3 == id3 and fixture.call("old_geometry_3d") == geo3 and rest3.normal.x > 0.99
	var alive: bool = fixture.call("live_count") == 4

	point2.position = Vector2(NAN, 0)
	point3.position = Vector3(4, INF, 0)
	var invalid: bool = fixture.call("point_2d", space2, point2, points2, false) == null \
		and fixture.call("point_3d", space3, point3, points3, false) == null
	var missing2 := PhysicsShapeQueryParameters2D.new()
	var missing3 := PhysicsShapeQueryParameters3D.new()
	invalid = invalid and fixture.call("pairs_2d", space2, missing2, pairs2, false) == null \
		and fixture.call("pairs_3d", space3, missing3, pairs3, false) == null \
		and fixture.call("rest_2d", space2, missing2, rest2, false) == null \
		and fixture.call("rest_3d", space3, missing3, rest3, false) == null
	params2.motion = Vector2(INF, 0)
	params3.motion = Vector3(NAN, 0, 0)
	invalid = invalid and fixture.call("pairs_2d", space2, params2, pairs2, false) == null \
		and fixture.call("pairs_3d", space3, params3, pairs3, false) == null \
		and fixture.call("rest_2d", space2, params2, rest2, false) == null \
		and fixture.call("rest_3d", space3, params3, rest3, false) == null
	var untouched := points2.get_intersection_count() == 1 and points3.get_intersection_count() == 1 \
		and pairs2.get_collision_count() == 1 and pairs3.get_collision_count() == 1 \
		and rest2.collider_id == id2[0] and rest3.collider_id == id3[0]

	point2.position = Vector2(4, 0)
	point3.position = Vector3(4, 0, 0)
	params2.motion = Vector2.ZERO
	params3.motion = Vector3.ZERO
	point2.exclude = [body2.get_rid()]
	point3.exclude = [body3.get_rid()]
	params2.exclude = [body2.get_rid()]
	params3.exclude = [body3.get_rid()]
	var missed: bool = fixture.call("point_2d", space2, point2, points2, false) == PackedInt64Array() \
		and fixture.call("point_3d", space3, point3, points3, false) == PackedInt64Array() \
		and fixture.call("pairs_2d", space2, params2, pairs2, false) == PackedFloat64Array() \
		and fixture.call("pairs_3d", space3, params3, pairs3, false) == PackedFloat64Array() \
		and fixture.call("rest_2d", space2, params2, rest2, false) == null \
		and fixture.call("rest_3d", space3, params3, rest3, false) == null
	body2.free()
	body3.free()
	var stale: bool = fixture.call("live_count") == 0
	var refs := [weakref(points2), weakref(points3), weakref(pairs2), weakref(pairs3), weakref(rest2), weakref(rest3)]
	points2 = null
	points3 = null
	pairs2 = null
	pairs3 = null
	rest2 = null
	rest3 = null
	if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
		var gc := Node.new()
		gc.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _frame in range(3):
			gc.call("CollectWrappers")
			await process_frame
		gc.free()
	await process_frame
	var released := refs.all(func(ref: WeakRef) -> bool: return ref.get_ref() == null)
	var retained: bool = fixture.call("old_point_2d") == id2 and fixture.call("old_point_3d") == id3 \
		and fixture.call("old_pairs_2d") == contacts2 and fixture.call("old_pairs_3d") == contacts3 \
		and fixture.call("old_rest_2d") == id2 and fixture.call("old_rest_3d") == id3 \
		and fixture.call("old_geometry_2d") == geo2 and fixture.call("old_geometry_3d") == geo3
	print("PHYSICS_CONTACT_SNAPSHOTS_SHARED point_2d=", point_2d, " point_3d=", point_3d,
		" pairs_2d=", pairs_2d, " pairs_3d=", pairs_3d, " rest_2d=", rest_2d, " rest_3d=", rest_3d,
		" alive=", alive, " invalid=", invalid, " untouched=", untouched, " missed=", missed,
		" stale=", stale, " retained=", retained, " released=", released)
	var passed := point_2d and point_3d and pairs_2d and pairs_3d and rest_2d and rest_3d \
		and alive and invalid and untouched and missed and stale and retained and released
	print("PHYSICS_CONTACT_SNAPSHOTS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)

func _xy(value: Vector2) -> PackedFloat64Array:
	return PackedFloat64Array([value.x, value.y])

func _xyz(value: Vector3) -> PackedFloat64Array:
	return PackedFloat64Array([value.x, value.y, value.z])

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
