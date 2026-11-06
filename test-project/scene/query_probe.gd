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
	# 3D point and shape queries against the same box (x 9..11): a point inside and outside, a radius-1 sphere at
	# x=2 moving +10 (front 3 → face 9 is 6 of 10, about 60%) and standing still away from it.
	var point_in: String = store.call("kotlin_point3d", anchor, 10.0)
	var point_out: String = store.call("kotlin_point3d", anchor, 0.0)
	var sweep: String = store.call("kotlin_shape3d", anchor, 2.0, 1.0, 10.0)
	var idle: String = store.call("kotlin_shape3d", anchor, 2.0, 1.0, 0.0)
	var against: String = store.call("kotlin_shape3d", anchor, 8.5, 1.0, 0.0)
	print("QUERY_3D point=", point_in, "/", point_out, " shape=", sweep, " / ", idle, " / ", against)
	_check(point_in == "Box" and point_out == "none", "the 3D point queries answered %s / %s" % [point_in, point_out])
	# (Unlike the 2D server, 3D `intersect_shape` tests the shape where it stands, not along its motion.)
	var safe3d := int(sweep.get_slice("safe=", 1).get_slice("%", 0))
	_check(sweep.begins_with("overlaps=none ") and safe3d >= 57 and safe3d <= 61, "the 3D sweep answered %s" % sweep)
	_check(idle == "overlaps=none safe=100%", "the still sphere answered %s" % idle)
	_check(against.begins_with("overlaps=Box "), "a sphere against the box answered %s" % against)
	var sprite := AnimatedSprite2D.new()
	var frames := SpriteFrames.new()
	frames.add_animation("run")
	frames.set_animation_speed("run", 60.0)
	frames.set_animation_loop("run", false)
	for i in 4:
		var texture := PlaceholderTexture2D.new()
		texture.size = Vector2(8, 8)
		frames.add_frame("run", texture)
	sprite.sprite_frames = frames
	add_child(sprite)
	var played: String = store.call("kotlin_play", sprite)
	print("QUERY_SPRITE ", played)
	_check(played == "playing=true animation=run frames=4", "playing answered %s" % played)
	# Wall-clock, not a frame count: headless frames can be far shorter than one 60 fps animation frame. The
	# animation does not loop, so after 0.2 s (12 frames' worth) it rests on its last frame.
	await get_tree().create_timer(0.2).timeout
	_check(int(store.call("kotlin_frame", sprite)) == 3 and sprite.frame == int(store.call("kotlin_frame", sprite)),
		"the sprite did not advance: Kotlin %s, engine %d" % [store.call("kotlin_frame", sprite), sprite.frame])
	# Matrix 1.5 — an AnimationTree state machine (Start → idle ⇄ run ⇄ jump) driven from Kotlin.
	var player := AnimationPlayer.new()
	var library := AnimationLibrary.new()
	for clip in ["idle", "run", "jump"]:
		var animation := Animation.new()
		animation.length = 0.5
		animation.loop_mode = Animation.LOOP_LINEAR
		library.add_animation(clip, animation)
	player.add_animation_library("", library)
	add_child(player)
	var machine := AnimationNodeStateMachine.new()
	for clip in ["idle", "run", "jump"]:
		var node := AnimationNodeAnimation.new()
		node.animation = clip
		machine.add_node(clip, node)
	var pairs := [["Start", "idle"], ["idle", "run"], ["run", "idle"], ["run", "jump"], ["jump", "run"]]
	for pair in pairs:
		var transition := AnimationNodeStateMachineTransition.new()
		transition.xfade_time = 0.0
		if pair[0] == "Start":
			# The default advance mode waits for a travel or a condition; leaving Start needs AUTO.
			transition.advance_mode = AnimationNodeStateMachineTransition.ADVANCE_MODE_AUTO
		machine.add_transition(pair[0], pair[1], transition)
	var tree := AnimationTree.new()
	tree.tree_root = machine
	add_child(tree)
	tree.anim_player = tree.get_path_to(player)
	tree.active = true
	for i in 5:
		await get_tree().process_frame
	var anim_start: String = store.call("kotlin_anim_state", tree)
	var travel: String = store.call("kotlin_anim_travel", tree, "jump")
	print("QUERY_ANIM start=", anim_start, " ", travel, " engine path=", tree.get("parameters/playback").get_travel_path())
	_check(anim_start == "current=idle playing=true", "the tree started in %s" % anim_start)
	# (The travel path is planned on the tree's next process step, so it is empty on both sides here; arrival is the
	# behaviour.)
	_check(travel.begins_with("path="), "kotlin_anim_travel answered %s" % travel)
	await get_tree().create_timer(0.3).timeout
	var arrived: String = store.call("kotlin_anim_state", tree)
	var engine_side: StringName = tree.get("parameters/playback").get_current_node()
	_check(arrived == "current=jump playing=true" and engine_side == &"jump", "after the travel Kotlin read %s, the engine %s" % [arrived, engine_side])
	store.call("kotlin_anim_start", tree, "idle")
	await get_tree().create_timer(0.1).timeout
	_check(store.call("kotlin_anim_state", tree) == "current=idle playing=true", "start(idle) left %s" % store.call("kotlin_anim_state", tree))
	# Matrix 1.5 — blend parameters from Kotlin. A BlendTree's Blend2 mixes two clips that key Target.position.x at
	# 0 and 100; Kotlin sets blend_amount = 0.25 and the engine poses the target at x = 25.
	var target := Node2D.new()
	target.name = "Target"
	add_child(target)
	var blend_player := AnimationPlayer.new()
	var blend_library := AnimationLibrary.new()
	for pair in [["low", 0.0], ["high", 100.0]]:
		var clip := Animation.new()
		clip.length = 1.0
		clip.loop_mode = Animation.LOOP_LINEAR
		var track := clip.add_track(Animation.TYPE_VALUE)
		clip.track_set_path(track, "Target:position:x")
		clip.track_insert_key(track, 0.0, pair[1])
		clip.track_insert_key(track, 1.0, pair[1])
		blend_library.add_animation(pair[0], clip)
	blend_player.add_animation_library("", blend_library)
	add_child(blend_player)
	var blend_tree := AnimationNodeBlendTree.new()
	var low := AnimationNodeAnimation.new()
	low.animation = "low"
	var high := AnimationNodeAnimation.new()
	high.animation = "high"
	blend_tree.add_node("low", low)
	blend_tree.add_node("high", high)
	blend_tree.add_node("mix", AnimationNodeBlend2.new())
	blend_tree.connect_node("mix", 0, "low")
	blend_tree.connect_node("mix", 1, "high")
	blend_tree.connect_node("output", 0, "mix")
	var mixer := AnimationTree.new()
	mixer.tree_root = blend_tree
	add_child(mixer)
	mixer.anim_player = mixer.get_path_to(blend_player)
	mixer.active = true
	var set_amount: String = store.call("kotlin_anim_param", mixer, "parameters/mix/blend_amount", 0.25)
	await get_tree().create_timer(0.2).timeout
	print("QUERY_BLEND ", set_amount, " engine amount=", mixer.get("parameters/mix/blend_amount"), " target x=", target.position.x)
	_check(set_amount == "set=0.25" and is_equal_approx(mixer.get("parameters/mix/blend_amount"), 0.25), "the blend amount read %s" % set_amount)
	_check(abs(target.position.x - 25.0) < 0.5, "a 0.25 blend of 0 and 100 posed the target at %s" % target.position.x)
	# A BlendSpace1D position round-trips the same way.
	var space := AnimationNodeBlendSpace1D.new()
	space.add_blend_point(low.duplicate(), 0.0)
	space.add_blend_point(high.duplicate(), 1.0)
	mixer.tree_root = space
	var set_position: String = store.call("kotlin_anim_param", mixer, "parameters/blend_position", 0.75)
	await get_tree().create_timer(0.2).timeout
	print("QUERY_BLEND_SPACE ", set_position, " target x=", target.position.x)
	_check(set_position == "set=0.75" and abs(target.position.x - 75.0) < 0.5, "the blend space position %s posed x=%s" % [set_position, target.position.x])
	print("QUERY_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "query_probe", failures)
