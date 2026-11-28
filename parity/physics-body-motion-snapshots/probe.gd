extends SceneTree

func _initialize() -> void:
	_probe.call_deferred()

func _probe() -> void:
	var script := load("res://scripts/kotlin_physics_body_motion_snapshots.kt") as Script
	var fixture := script.new() as Resource if script and script.can_instantiate() else null
	if fixture == null:
		print("PHYSICS_BODY_MOTION_SNAPSHOTS_RESULT failures=1")
		quit(1)
		return
	var obstacle2 := _body_2d(StaticBody2D.new(), 4.0)
	var mover2 := _body_2d(CharacterBody2D.new(), 0.0)
	var obstacle3 := _body_3d(StaticBody3D.new(), 4.0, true)
	var mover3 := _body_3d(CharacterBody3D.new(), 0.0, false)
	var parameters2 := PhysicsTestMotionParameters2D.new()
	parameters2.motion = Vector2(8, 0)
	var parameters3 := PhysicsTestMotionParameters3D.new()
	parameters3.motion = Vector3(8, 0, 0)
	parameters3.max_collisions = 4
	var result2 := PhysicsTestMotionResult2D.new()
	var result3 := PhysicsTestMotionResult3D.new()
	await physics_frame
	await physics_frame
	var snapshot2: Variant = fixture.call("query_2d", mover2, parameters2, result2, true)
	var snapshot3: Variant = fixture.call("query_3d", mover3, parameters3, result3, true)
	var ids2 := _ids_2d(result2)
	var ids3 := _ids_3d(result3)
	var exact2: bool = snapshot2 == _data_2d(result2) and snapshot2.size() == 13 \
		and ids2 == PackedInt64Array([obstacle2.get_instance_id(), obstacle2.get_rid().get_id(), 0, 0]) \
		and fixture.call("old_ids_2d") == ids2 and _blocked(result2.get_collision_safe_fraction(), result2.get_collision_unsafe_fraction())
	var exact3: bool = snapshot3 == _data_3d(result3) and snapshot3.size() == 8 + 10 * result3.get_collision_count() \
		and fixture.call("old_ids_3d") == ids3 and _blocked(result3.get_collision_safe_fraction(), result3.get_collision_unsafe_fraction())
	var multiple := result3.get_collision_count() in range(2, 5)
	for index in range(result3.get_collision_count()):
		multiple = multiple and ids3[index * 4] == obstacle3.get_instance_id() and ids3[index * 4 + 1] == obstacle3.get_rid().get_id()
	var alive: bool = fixture.call("live_count") == 1 + result3.get_collision_count()
	var unmoved := mover2.position == Vector2.ZERO and mover3.position == Vector3.ZERO

	var detached2 := CharacterBody2D.new()
	var detached3 := CharacterBody3D.new()
	var detached: bool = fixture.call("query_2d", detached2, parameters2, result2, false) == null \
		and fixture.call("query_3d", detached3, parameters3, result3, false) == null
	detached2.free()
	detached3.free()
	parameters2.motion = Vector2(NAN, 0)
	parameters3.motion = Vector3(8, INF, 0)
	var invalid: bool = fixture.call("query_2d", mover2, parameters2, result2, false) == null \
		and fixture.call("query_3d", mover3, parameters3, result3, false) == null
	parameters2.motion = Vector2(8, 0)
	parameters3.motion = Vector3(8, 0, 0)
	parameters3.max_collisions = 33
	invalid = invalid and fixture.call("query_3d", mover3, parameters3, result3, false) == null
	var untouched: bool = _data_2d(result2) == snapshot2 and _data_3d(result3) == snapshot3

	parameters3.max_collisions = 1
	var capped: Variant = fixture.call("query_3d", mover3, parameters3, result3, false)
	var capacity: bool = result3.get_collision_count() == 1 and capped == _data_3d(result3)
	parameters2.exclude_bodies = [obstacle2.get_rid()]
	parameters3.exclude_bodies = [obstacle3.get_rid()]
	var clear2: Variant = fixture.call("query_2d", mover2, parameters2, result2, false)
	var clear3: Variant = fixture.call("query_3d", mover3, parameters3, result3, false)
	var cleared: bool = clear2 == PackedFloat64Array([8, 0, 0, 0, -1, -1]) \
		and clear3 == PackedFloat64Array([8, 0, 0, 0, 0, 0, -1, -1]) \
		and result2.get_travel() == Vector2(8, 0) and result3.get_travel() == Vector3(8, 0, 0)
	obstacle2.free()
	obstacle3.free()
	mover2.free()
	mover3.free()
	var stale: bool = fixture.call("live_count") == 0
	var refs := [weakref(result2), weakref(result3)]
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
	var released := refs.all(func(ref: WeakRef) -> bool: return ref.get_ref() == null)
	var retained: bool = fixture.call("old_data_2d") == snapshot2 and fixture.call("old_data_3d") == snapshot3 \
		and fixture.call("old_ids_2d") == ids2 and fixture.call("old_ids_3d") == ids3
	print("PHYSICS_BODY_MOTION_SNAPSHOTS_SHARED exact_2d=", exact2, " exact_3d=", exact3,
		" multiple=", multiple, " alive=", alive, " unmoved=", unmoved, " detached=", detached,
		" invalid=", invalid, " untouched=", untouched, " capacity=", capacity, " cleared=", cleared,
		" stale=", stale, " retained=", retained, " released=", released)
	var passed := exact2 and exact3 and multiple and alive and unmoved and detached and invalid and untouched \
		and capacity and cleared and stale and retained and released
	print("PHYSICS_BODY_MOTION_SNAPSHOTS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)

func _blocked(safe: float, unsafe: float) -> bool:
	return 0.30 < safe and safe <= unsafe and unsafe < 0.45

func _xy(value: Vector2) -> PackedFloat64Array:
	return PackedFloat64Array([value.x, value.y])

func _xyz(value: Vector3) -> PackedFloat64Array:
	return PackedFloat64Array([value.x, value.y, value.z])

func _data_2d(result: PhysicsTestMotionResult2D) -> PackedFloat64Array:
	return _xy(result.get_travel()) + _xy(result.get_remainder()) \
		+ PackedFloat64Array([result.get_collision_safe_fraction(), result.get_collision_unsafe_fraction()]) \
		+ _xy(result.get_collision_point()) + _xy(result.get_collision_normal()) + _xy(result.get_collider_velocity()) \
		+ PackedFloat64Array([result.get_collision_depth()])

func _data_3d(result: PhysicsTestMotionResult3D) -> PackedFloat64Array:
	var values := _xyz(result.get_travel()) + _xyz(result.get_remainder()) \
		+ PackedFloat64Array([result.get_collision_safe_fraction(), result.get_collision_unsafe_fraction()])
	for i in range(result.get_collision_count()):
		values.append_array(_xyz(result.get_collision_point(i)) + _xyz(result.get_collision_normal(i)) \
			+ _xyz(result.get_collider_velocity(i)) + PackedFloat64Array([result.get_collision_depth(i)]))
	return values

func _ids_2d(result: PhysicsTestMotionResult2D) -> PackedInt64Array:
	return PackedInt64Array([result.get_collider_id(), result.get_collider_rid().get_id(),
		result.get_collider_shape(), result.get_collision_local_shape()])

func _ids_3d(result: PhysicsTestMotionResult3D) -> PackedInt64Array:
	var values := PackedInt64Array()
	for i in range(result.get_collision_count()):
		values.append_array(PackedInt64Array([result.get_collider_id(i), result.get_collider_rid(i).get_id(),
			result.get_collider_shape(i), result.get_collision_local_shape(i)]))
	return values

func _body_2d(body: PhysicsBody2D, x: float) -> PhysicsBody2D:
	body.position.x = x
	var collision := CollisionShape2D.new()
	var shape := RectangleShape2D.new()
	shape.size = Vector2.ONE
	collision.shape = shape
	body.add_child(collision)
	root.add_child(body)
	return body

func _body_3d(body: PhysicsBody3D, x: float, separate: bool) -> PhysicsBody3D:
	body.position.x = x
	for y in [-0.85, 0.85] if separate else [0.0]:
		var collision := CollisionShape3D.new()
		var shape := BoxShape3D.new()
		shape.size = Vector3.ONE if separate else Vector3(1, 3, 1)
		collision.position.y = y
		collision.shape = shape
		body.add_child(collision)
	root.add_child(body)
	return body
