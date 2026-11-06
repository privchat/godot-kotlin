extends Node2D

# P5-26 — matrix 1.5/1.6: a ray cast from Kotlin hits a StaticBody2D wall (the Dictionary answer read as a Kotlin map
# with object, Vector2 and RID values), a ray that passes the wall misses, and an AnimatedSprite2D played from Kotlin
# advances frames.

var failures := 0

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("QUERY_FAIL ", detail)

func _ready() -> void:
	var store := Node2D.new()
	store.set_script(load("res://scripts/query_store.kt"))
	add_child(store)
	var wall := StaticBody2D.new()
	wall.name = "Wall"
	wall.position = Vector2(200, 0)
	var shape := CollisionShape2D.new()
	var rect := RectangleShape2D.new()
	rect.size = Vector2(20, 100)
	shape.shape = rect
	wall.add_child(shape)
	add_child(wall)
	for i in 3:
		await get_tree().physics_frame
	var ray: String = store.call("kotlin_ray", 0.0, 400.0, 0.0)
	print("QUERY_RAY ", ray)
	_check(ray == "hit=Wall x=190 rid=true keys=collider,collider_id,normal,position,rid,shape", "the ray answered %s" % ray)
	var miss: String = store.call("kotlin_ray", 0.0, 400.0, 300.0)
	_check(miss == "miss", "a ray past the wall answered %s" % miss)
	# Matrix 1.6 — point and shape queries against the same wall (its box spans x 190..210, y -50..50).
	var inside: String = store.call("kotlin_point", 200.0, 0.0)
	var outside: String = store.call("kotlin_point", 0.0, 0.0)
	print("QUERY_POINT ", inside, " / ", outside)
	_check(inside == "Wall" and outside == "none", "the point queries answered %s / %s" % [inside, outside])
	# A radius-10 circle at x=100 moving +200: no overlap at the start, and it can travel about 40% (front edge
	# 110 → wall face 190 is 80 of 200) before it touches; at x=195 it overlaps the wall and has rest info.
	# (`intersect_shape` and `get_rest_info` sweep the query's `motion` too, so the moving circle does reach the wall;
	# standing still at x=100 it overlaps nothing.)
	var cast: String = store.call("kotlin_shape", 100.0, 0.0, 10.0, 200.0)
	var still: String = store.call("kotlin_shape", 100.0, 0.0, 10.0, 0.0)
	var touching: String = store.call("kotlin_shape", 195.0, 0.0, 10.0, 0.0)
	print("QUERY_SHAPE ", cast, " / ", still, " / ", touching)
	var safe := int(cast.get_slice("safe=", 1).get_slice("%", 0))
	_check(cast.begins_with("overlaps=Wall ") and safe >= 37 and safe <= 41, "the cast answered %s" % cast)
	_check(still == "overlaps=none safe=100% rest=", "the still circle answered %s" % still)
	_check(touching.begins_with("overlaps=Wall ") and touching.contains("rest=collider_id,linear_velocity,normal,point,rid,shape"),
		"the overlapping shape answered %s" % touching)
	# A 3D ray: a StaticBody3D box (2 units wide, centred at x=10) in this scene's 3D world.
	var anchor := Node3D.new()
	add_child(anchor)
	var box := StaticBody3D.new()
	box.name = "Box"
	box.position = Vector3(10, 0, 0)
	var box_shape := CollisionShape3D.new()
	var cube := BoxShape3D.new()
	cube.size = Vector3(2, 2, 2)
	box_shape.shape = cube
	box.add_child(box_shape)
	add_child(box)
	for i in 3:
		await get_tree().physics_frame
	var ray3d: String = store.call("kotlin_ray3d", anchor, 0.0, 20.0, 0.0)
	var miss3d: String = store.call("kotlin_ray3d", anchor, 0.0, 20.0, 5.0)
	print("QUERY_RAY3D ", ray3d, " / ", miss3d)
	_check(ray3d == "hit=Box x=9" and miss3d == "miss", "the 3D rays answered %s / %s" % [ray3d, miss3d])
	var sprite := AnimatedSprite2D.new()
	var frames := SpriteFrames.new()
	frames.add_animation("run")
	frames.set_animation_speed("run", 60.0)
	for i in 4:
		var texture := PlaceholderTexture2D.new()
		texture.size = Vector2(8, 8)
		frames.add_frame("run", texture)
	sprite.sprite_frames = frames
	add_child(sprite)
	var played: String = store.call("kotlin_play", sprite)
	print("QUERY_SPRITE ", played)
	_check(played == "playing=true animation=run frames=4", "playing answered %s" % played)
	for i in 10:
		await get_tree().process_frame
	_check(int(store.call("kotlin_frame", sprite)) > 0 and sprite.frame == int(store.call("kotlin_frame", sprite)),
		"the sprite did not advance: Kotlin %s, engine %d" % [store.call("kotlin_frame", sprite), sprite.frame])
	print("QUERY_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "query_probe", failures)
