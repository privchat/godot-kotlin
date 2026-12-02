extends SceneTree

const SCRIPT := "res://scripts/kotlin_shape_cast_snapshots.kt"

func _initialize() -> void:
	run.call_deferred()


func obstacle2(y: float) -> StaticBody2D:
	var body := StaticBody2D.new()
	body.position = Vector2(5, y)
	body.constant_linear_velocity = Vector2(1.25, 0)
	var collision := CollisionShape2D.new()
	var box := RectangleShape2D.new()
	box.size = Vector2(1, 1)
	collision.shape = box
	body.add_child(collision)
	root.add_child(body)
	return body


func obstacle3(y: float) -> StaticBody3D:
	var body := StaticBody3D.new()
	body.position = Vector3(5, y, 0)
	body.constant_linear_velocity = Vector3(1.25, 0, 0)
	var collision := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3.ONE
	collision.shape = box
	body.add_child(collision)
	root.add_child(body)
	return body


func unit2() -> ShapeCast2D:
	var cast := ShapeCast2D.new()
	cast.enabled = false
	cast.target_position = Vector2(10, 0)
	var shape := RectangleShape2D.new()
	shape.size = Vector2(2, 4)
	cast.shape = shape
	return cast


func unit3() -> ShapeCast3D:
	var cast := ShapeCast3D.new()
	cast.enabled = false
	cast.target_position = Vector3(10, 0, 0)
	var shape := BoxShape3D.new()
	shape.size = Vector3(2, 4, 2)
	cast.shape = shape
	return cast


func checked_record(row: Dictionary, dimensions: int) -> bool:
	var vector_type := TYPE_VECTOR2 if dimensions == 2 else TYPE_VECTOR3
	return row.size() == 7 and row.keys().all(func(key): return typeof(key) == TYPE_STRING) \
		and typeof(row.point) == vector_type and typeof(row.normal) == vector_type \
		and typeof(row.linear_velocity) == vector_type and row.linear_velocity.x == 1.25 \
		and typeof(row.rid) == TYPE_RID and typeof(row.collider_id) == TYPE_INT and typeof(row.shape) == TYPE_INT \
		and is_instance_valid(row.collider) and row.collider.get_instance_id() == row.collider_id


func exact_contacts(actor: Resource, cast: Node, dimensions: int) -> bool:
	var raw: Array = cast.get_collision_result()
	if raw.get_typed_builtin() != TYPE_NIL or raw.size() != 2:
		return false
	var ids := []
	for row in raw:
		if not checked_record(row, dimensions):
			return false
		ids.append_array([row.collider_id, row.rid.get_id(), row.shape, 1])
	return actor.call("measure", dimensions) == ids \
		and actor.call("match" + str(dimensions), cast.get_instance_id()) == true


func negative(actor: Resource, cast: Node, dimensions: int) -> bool:
	var callback := "scan" + str(dimensions)
	var id := cast.get_instance_id()
	var old: Array = actor.call("measure", dimensions)
	var old_motion: Vector2 = actor.call("motion", dimensions)
	var shape: Resource = cast.shape
	cast.shape = null
	var refused: bool = actor.call(callback, id, true) == false and cast.get_collision_count() == 2
	cast.shape = shape
	for capacity in [0, -1, 257]:
		cast.max_results = capacity
		refused = actor.call(callback, id, true) == false and cast.get_collision_count() == 2 and refused
	cast.max_results = 2
	for margin in [-1.0, NAN, INF]:
		cast.margin = margin
		refused = actor.call(callback, id, true) == false and cast.get_collision_count() == 2 and refused
	cast.margin = 0.0
	var target: Variant = cast.target_position
	cast.target_position = Vector2(INF, 0) if dimensions == 2 else Vector3(INF, 0, 0)
	refused = actor.call(callback, id, true) == false and cast.get_collision_count() == 2 and refused
	cast.target_position = target
	var unmounted: Node = unit2() if dimensions == 2 else unit3()
	refused = actor.call(callback, unmounted.get_instance_id(), true) == false and refused
	unmounted.free()
	var unrelated := Node.new()
	refused = actor.call(callback, unrelated.get_instance_id(), false) == false and refused
	unrelated.free()
	var worker := Thread.new()
	var threaded := worker.start(func(): return actor.call(callback, id, true)) == OK
	if threaded:
		threaded = worker.wait_to_finish() == false
	return threaded and refused and actor.call("measure", dimensions) == old and actor.call("motion", dimensions) == old_motion \
		and cast.get_collision_count() == 2


func run_world(actor: Resource, dimensions: int) -> Dictionary:
	var cast: Node = unit2() if dimensions == 2 else unit3()
	var first: Node = obstacle2(-1.0) if dimensions == 2 else obstacle3(-1.0)
	var second: Node = obstacle2(1.0) if dimensions == 2 else obstacle3(1.0)
	var shape_ref: WeakRef = weakref(cast.shape)
	root.add_child(cast)
	for frame in range(3):
		await physics_frame
	var callback := "scan" + str(dimensions)
	var id := cast.get_instance_id()
	cast.max_results = 2
	var hit: bool = actor.call(callback, id, true) == true and exact_contacts(actor, cast, dimensions)
	var fraction: Vector2 = actor.call("motion", dimensions)
	var clamped := fraction.x * 10
	var travel: bool = clamped > 3.0 and clamped < 4.0 \
		and fraction.x == cast.get_closest_collision_safe_fraction() and fraction.y == cast.get_closest_collision_unsafe_fraction()
	cast.max_results = 1
	var cap: bool = actor.call(callback, id, true) == true and actor.call("measure", dimensions).size() == 4
	cast.max_results = 2
	hit = actor.call(callback, id, true) == true and exact_contacts(actor, cast, dimensions) and hit
	var atomic := negative(actor, cast, dimensions)
	cast.position = Vector2(5, 0) if dimensions == 2 else Vector3(5, 0, 0)
	cast.target_position = Vector2.ZERO if dimensions == 2 else Vector3.ZERO
	var overlap: bool = actor.call(callback, id, true) == true and actor.call("motion", dimensions) == Vector2.ZERO \
		and exact_contacts(actor, cast, dimensions)
	var ids: Array = actor.call("measure", dimensions)
	var gone := ids.duplicate()
	for i in range(3, gone.size(), 4):
		gone[i] = 0
	first.free()
	second.free()
	var expired: bool = actor.call("measure", dimensions) == gone and actor.call(callback, id, false) == true \
		and actor.call("measure", dimensions) == gone
	var zero_miss: bool = actor.call(callback, id, true) == true and actor.call("measure", dimensions).is_empty() \
		and actor.call("motion", dimensions) == Vector2.ZERO
	cast.target_position = Vector2(10, 0) if dimensions == 2 else Vector3(10, 0, 0)
	var clear: bool = actor.call(callback, id, true) == true and actor.call("measure", dimensions).is_empty() \
		and actor.call("motion", dimensions) == Vector2.ONE
	cast.free()
	var stale: bool = actor.call(callback, id, false) == false
	return {"hit": hit, "travel": travel, "cap": cap, "atomic": atomic, "overlap": overlap,
		"expired": expired, "clear": zero_miss and clear and stale, "shape": shape_ref}


func release_refs(refs: Array) -> bool:
	for attempt in 10:
		if refs.all(func(reference: WeakRef): return reference.get_ref() == null):
			return true
		if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
			var gc := Node.new()
			gc.set_script(load("res://scripts/BuildProfileLifetime.cs"))
			gc.call("CollectWrappers")
			gc.free()
		await process_frame
	return refs.all(func(reference: WeakRef): return reference.get_ref() == null)


func run() -> void:
	var script := load(SCRIPT) as Script
	var actor := script.new() as Resource if script and script.can_instantiate() else null
	if actor == null:
		print("SHAPE_CAST_SNAPSHOTS_RESULT failures=1")
		quit(1)
		return
	var two := await run_world(actor, 2)
	var three := await run_world(actor, 3)
	var refs := [weakref(actor), two.shape, three.shape]
	actor = null
	var cleanup := await release_refs(refs)
	var modes := {}
	for key in ["hit", "travel", "cap", "atomic", "overlap", "expired", "clear"]:
		modes[key] = two[key] and three[key]
	var passed := cleanup and modes.values().all(func(value): return value)
	if not passed:
		print("ShapeCast details 2D=", two, " 3D=", three)
	print("SHAPE_CAST_SNAPSHOTS_SHARED hit=", modes.hit, " travel=", modes.travel, " cap=", modes.cap,
		" atomic=", modes.atomic, " overlap=", modes.overlap, " expired=", modes.expired, " clear=", modes.clear, " cleanup=", cleanup)
	print("SHAPE_CAST_SNAPSHOTS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
