extends SceneTree

class LocalRelay:
	extends Node

	func transfer(source_2d: RID, target_2d: RID, source_3d: RID, target_3d: RID) -> bool:
		var polygon: PackedVector2Array = PhysicsServer2D.shape_get_data(source_2d)
		var terrain: Dictionary = PhysicsServer3D.shape_get_data(source_3d)
		if polygon.size() != 4 or not terrain.heights is PackedFloat32Array or terrain.heights.size() != 9:
			return false
		PhysicsServer2D.shape_set_data(target_2d, polygon)
		PhysicsServer3D.shape_set_data(target_3d, terrain)
		return PhysicsServer2D.shape_get_data(target_2d) == polygon and PhysicsServer3D.shape_get_data(target_3d) == terrain

const POLYGON := [Vector2(-2, -2), Vector2(2, -2), Vector2(2, 2), Vector2(-2, 2)]
const HEIGHTS := [2.0, 2.0, 2.0, 2.0, 2.0, 2.0, 2.0, 2.0, 2.0]

func _initialize() -> void:
	call_deferred("_run")

func _run() -> void:
	var relay: Node
	if "--stock" in OS.get_cmdline_user_args():
		relay = LocalRelay.new()
	else:
		var script := load("res://scripts/kotlin_physics_shape_data.kt")
		if script == null or not script.can_instantiate():
			quit(1)
			return
		relay = script.new()
	root.add_child(relay)
	var source_2d := PhysicsServer2D.convex_polygon_shape_create()
	var target_2d := PhysicsServer2D.convex_polygon_shape_create()
	var source_3d := PhysicsServer3D.heightmap_shape_create()
	var target_3d := PhysicsServer3D.heightmap_shape_create()
	PhysicsServer2D.shape_set_data(source_2d, PackedVector2Array(POLYGON))
	PhysicsServer3D.shape_set_data(source_3d, {"width": 3, "depth": 3, "heights": PackedFloat32Array(HEIGHTS),
		"min_height": 2.0, "max_height": 2.0})
	var typed: bool = relay.call("transfer", source_2d, target_2d, source_3d, target_3d)
	PhysicsServer2D.free_rid(source_2d)
	PhysicsServer3D.free_rid(source_3d)
	if not typed:
		PhysicsServer2D.free_rid(target_2d)
		PhysicsServer3D.free_rid(target_3d)
		relay.free()
		print("PHYSICS_SHAPE_DATA_RESULT failures=1")
		quit(1)
		return
	var body_2d := PhysicsServer2D.body_create()
	var body_3d := PhysicsServer3D.body_create()
	var world_2d := root.find_world_2d()
	var world_3d := root.find_world_3d()
	PhysicsServer2D.body_set_mode(body_2d, PhysicsServer2D.BODY_MODE_STATIC)
	PhysicsServer3D.body_set_mode(body_3d, PhysicsServer3D.BODY_MODE_STATIC)
	PhysicsServer2D.body_set_space(body_2d, world_2d.space)
	PhysicsServer3D.body_set_space(body_3d, world_3d.space)
	PhysicsServer2D.body_add_shape(body_2d, target_2d)
	PhysicsServer3D.body_add_shape(body_3d, target_3d)
	await physics_frame
	await physics_frame
	var space_2d := world_2d.direct_space_state
	var space_3d := world_3d.direct_space_state
	var ray_2d := PhysicsRayQueryParameters2D.create(Vector2(-4, 0), Vector2(4, 0))
	var ray_3d := PhysicsRayQueryParameters3D.create(Vector3(0.125, 10, 0.125), Vector3(0.125, -10, 0.125))
	var hit_2d := space_2d.intersect_ray(ray_2d)
	var hit_3d := space_3d.intersect_ray(ray_3d)
	var polygon: bool = hit_2d.get("rid") == body_2d and hit_2d.position.is_equal_approx(Vector2(-2, 0))
	var terrain: bool = hit_3d.get("rid") == body_3d and hit_3d.position.is_equal_approx(Vector3(0.125, 2, 0.125))
	var distant := space_2d.intersect_ray(PhysicsRayQueryParameters2D.create(Vector2(-4, 20), Vector2(4, 20))).is_empty() \
		and space_3d.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(20, 10, 20), Vector3(20, -10, 20))).is_empty()
	PhysicsServer2D.free_rid(body_2d)
	PhysicsServer3D.free_rid(body_3d)
	PhysicsServer2D.free_rid(target_2d)
	PhysicsServer3D.free_rid(target_3d)
	await physics_frame
	var released := world_2d.direct_space_state.intersect_ray(ray_2d).is_empty() \
		and world_3d.direct_space_state.intersect_ray(ray_3d).is_empty()
	relay.free()
	print("PHYSICS_SHAPE_DATA typed=", typed, " polygon=", polygon, " terrain=", terrain,
		" distant=", distant, " released=", released)
	var ok := typed and polygon and terrain and distant and released
	print("PHYSICS_SHAPE_DATA_RESULT failures=", 0 if ok else 1)
	quit(0 if ok else 1)
