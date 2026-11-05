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
