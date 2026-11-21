extends Node

# P5-129 — matrix 1.15: two virtuals reached through their engine callers, not called from GDScript.
# `_integrate_forces` is called by the 2D physics server each step on a RigidBody2D whose script defines it; the
# Kotlin body sets the velocity through the PhysicsDirectBodyState2D it receives, and the body moves with it.
# `_input_event` is called by the viewport's physics-object picking for a mouse press over a pickable Area2D.
# P5-139 adds the 3D server's `_integrate_forces`, 3D picking's `_mouse_enter`/`_input_event` through a Camera3D, and a
# Kotlin Texture2D the engine sizes, hit-tests, draws and copies for a scene (`_get_width`/`_get_height`,
# `_has_alpha`/`_is_pixel_opaque`, `_draw_rect`, `_setup_local_to_scene`) — each reached through its engine caller.

var failures := 0

func _ready() -> void:
	var body := RigidBody2D.new()
	body.set_script(load("res://scripts/physics_virtuals.kt"))
	body.gravity_scale = 0.0
	var circle := CollisionShape2D.new()
	var shape := CircleShape2D.new()
	shape.radius = 4.0
	circle.shape = shape
	body.add_child(circle)
	add_child(body)
	var area := Area2D.new()
	area.set_script(load("res://scripts/pick_area.kt"))
	area.input_pickable = true
	area.position = Vector2(300, 200)
	var rect := CollisionShape2D.new()
	var box := RectangleShape2D.new()
	box.size = Vector2(60, 60)
	rect.shape = box
	area.add_child(rect)
	add_child(area)
	get_viewport().physics_object_picking = true
	get_viewport().physics_object_picking_sort = true
	for i in 10:
		await get_tree().physics_frame
	var state := str(body.call("kotlin_state"))
	print("PHYSICS_VIRTUALS body=", state, " velocity=", body.linear_velocity, " position=", body.position)
	_check(state.begins_with("script=PhysicsVirtuals ") and not state.contains("integrations=0 ") and state.ends_with("speed=30.0"), "_integrate_forces did not run in Kotlin: %s" % state)
	_check(is_equal_approx(body.linear_velocity.x, 30.0) and body.position.x > 1.0, "the state's velocity did not move the body: %s / %s" % [str(body.linear_velocity), str(body.position)])
	for pressed in [true, false]:
		var press := InputEventMouseButton.new()
		press.button_index = MOUSE_BUTTON_LEFT
		press.button_mask = MOUSE_BUTTON_MASK_LEFT if pressed else 0
		press.pressed = pressed
		press.position = Vector2(300, 200)
		press.global_position = Vector2(300, 200)
		get_viewport().push_input(press, true)
		for i in 3:
			await get_tree().physics_frame
	var picked := str(area.call("kotlin_state"))
	print("PHYSICS_VIRTUALS area=", picked)
	_check(picked == "script=PickArea picks=1 shape=0 viewport=true", "_input_event did not reach the Kotlin Area2D: %s" % picked)
	_check(body.call("kotlin_names", 1, 2, 3) == 123, "parameters named self/frame/state answered %s" % str(body.call("kotlin_names", 1, 2, 3)))
	await _shape_hover_2d()
	await _virtuals_3d()
	await _texture_virtuals()
	body.free()
	area.free()
	print("PHYSICS_VIRTUALS_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "physics_virtuals_probe", failures)

func _picking_frames() -> void:
	for frame in range(4):
		await get_tree().physics_frame
		await get_tree().process_frame

func _move_picking_mouse(viewport: SubViewport, position: Vector2) -> void:
	var motion := InputEventMouseMotion.new()
	motion.position = position
	motion.global_position = position
	viewport.push_input(motion, true)
	await _picking_frames()

func _shape_hover_2d() -> void:
	# A separate physics world and synthetic viewport-local input keep the trace independent of the host pointer.
	var viewport := SubViewport.new()
	viewport.size = Vector2i(200, 100)
	viewport.world_2d = World2D.new()
	viewport.physics_object_picking = true
	add_child(viewport)
	viewport.notify_mouse_entered()
	var area := Area2D.new()
	area.set_script(load("res://scripts/pick_area.kt"))
	var signals: Array[String] = []
	area.mouse_shape_entered.connect(func(index: int) -> void: signals.append("enter:%d" % index))
	area.mouse_shape_exited.connect(func(index: int) -> void: signals.append("exit:%d" % index))
	viewport.add_child(area)
	var first := Vector2(40, 40)
	var second := Vector2(80, 40)
	var empty := Vector2(120, 40)
	for center in [first, second]:
		var collision := CollisionShape2D.new()
		var circle := CircleShape2D.new()
		circle.radius = 12.0
		collision.shape = circle
		collision.position = center
		area.add_child(collision)
	await _picking_frames()
	await _move_picking_mouse(viewport, empty)
	var misses: bool = area.call("kotlin_shape_events") == "" and signals.is_empty()
	area.input_pickable = false
	await _move_picking_mouse(viewport, first)
	await _move_picking_mouse(viewport, second)
	await _move_picking_mouse(viewport, empty)
	var unpickable: bool = area.call("kotlin_shape_events") == "" and signals.is_empty()
	area.input_pickable = true
	await _move_picking_mouse(viewport, first)
	var entered: bool = area.call("kotlin_shape_events") == "enter:0"
	await _move_picking_mouse(viewport, first)
	var stable: bool = area.call("kotlin_shape_events") == "enter:0" and signals == ["enter:0"]
	await _move_picking_mouse(viewport, second)
	var switched: bool = area.call("kotlin_shape_events") == "enter:0,enter:1,exit:0"
	await _move_picking_mouse(viewport, empty)
	var trace := str(area.call("kotlin_shape_events"))
	var expected := "enter:0,enter:1,exit:0,exit:1"
	var exact := trace == expected and ",".join(signals) == expected
	var area_id := area.get_instance_id()
	var viewport_id := viewport.get_instance_id()
	area.queue_free()
	await _picking_frames()
	await _move_picking_mouse(viewport, first)
	var no_stale := not is_instance_id_valid(area_id) and ",".join(signals) == expected
	viewport.notify_mouse_exited()
	viewport.queue_free()
	await _picking_frames()
	var cleaned := no_stale and not is_instance_id_valid(viewport_id)
	print("PHYSICS_VIRTUALS shape2d trace=", trace, " misses=", misses, " unpickable=", unpickable,
		" entered=", entered, " stable=", stable, " switched=", switched, " signal_match=", exact, " cleaned=", cleaned)
	_check(misses and unpickable and entered and stable and switched and exact and cleaned,
		"2D shape picking did not preserve exact hover transitions, refusal or cleanup")

func _virtuals_3d() -> void:
	var world := Node3D.new()
	add_child(world)
	var body := RigidBody3D.new()
	body.set_script(load("res://scripts/physics_virtuals_3d.kt"))
	body.gravity_scale = 0.0
	body.position = Vector3(20, 0, 0)
	var sphere_shape := CollisionShape3D.new()
	var sphere := SphereShape3D.new()
	sphere.radius = 0.25
	sphere_shape.shape = sphere
	body.add_child(sphere_shape)
	world.add_child(body)
	var camera := Camera3D.new()
	camera.position = Vector3(0, 0, 5)
	world.add_child(camera)
	camera.current = true
	var area := Area3D.new()
	area.set_script(load("res://scripts/pick_area_3d.kt"))
	var box_shape := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(2, 2, 2)
	box_shape.shape = box
	area.add_child(box_shape)
	world.add_child(area)
	var signal_enters := [0]
	var signal_exits := [0]
	area.mouse_entered.connect(func() -> void: signal_enters[0] += 1)
	area.mouse_exited.connect(func() -> void: signal_exits[0] += 1)
	for i in 10:
		await get_tree().physics_frame
	var state := str(body.call("kotlin_state"))
	print("PHYSICS_VIRTUALS body3d=", state, " velocity=", body.linear_velocity, " position=", body.position)
	_check(state.begins_with("script=PhysicsVirtuals3D ") and not state.contains("integrations=0 ") and state.ends_with("speed=-4.0"), "_integrate_forces (3D) did not run in Kotlin: %s" % state)
	_check(is_equal_approx(body.linear_velocity.z, -4.0) and body.position.z < -0.1, "the 3D state's velocity did not move the body: %s / %s" % [str(body.linear_velocity), str(body.position)])
	var center := get_viewport().get_visible_rect().size / 2.0
	var motion := InputEventMouseMotion.new()
	motion.position = center
	motion.global_position = center
	get_viewport().push_input(motion, true)
	for i in 3:
		await get_tree().physics_frame
	for pressed in [true, false]:
		var press := InputEventMouseButton.new()
		press.button_index = MOUSE_BUTTON_LEFT
		press.button_mask = MOUSE_BUTTON_MASK_LEFT if pressed else 0
		press.pressed = pressed
		press.position = center
		press.global_position = center
		get_viewport().push_input(press, true)
		for i in 3:
			await get_tree().physics_frame
	# P5-146 — the pointer moves off the area: `_mouse_exit`, counted against the engine's own `mouse_exited`.
	var away := InputEventMouseMotion.new()
	away.position = Vector2(4, 4)
	away.global_position = Vector2(4, 4)
	get_viewport().push_input(away, true)
	for i in 3:
		await get_tree().physics_frame
	var picked := str(area.call("kotlin_state"))
	print("PHYSICS_VIRTUALS area3d=", picked, " viewport=", get_viewport().get_visible_rect().size, " mouse_entered=", signal_enters[0], " mouse_exited=", signal_exits[0])
	# `_mouse_enter` runs as often as the engine emits `mouse_entered` for the same hover (the viewport re-evaluates
	# hover on the press and release too); the count is the engine's, compared with its own signal.
	_check(signal_enters[0] >= 1 and signal_exits[0] >= 1 and picked == "script=PickArea3D enters=%d exits=%d picks=1 shape=0 camera=true hitZ=1.0 normalZ=1.0" % [signal_enters[0], signal_exits[0]],
		"3D picking did not reach the Kotlin Area3D: %s (mouse_entered %d, mouse_exited %d)" % [picked, signal_enters[0], signal_exits[0]])
	world.free()

func _texture_virtuals() -> void:
	var tex := Texture2D.new()
	tex.set_script(load("res://scripts/kotlin_texture.kt"))
	var rect := TextureRect.new()
	rect.texture = tex
	add_child(rect)
	await get_tree().process_frame
	var minimum := rect.get_combined_minimum_size()
	rect.size = Vector2(48, 32)
	rect.queue_redraw()
	for i in 3:
		await get_tree().process_frame
	var sprite := Sprite2D.new()
	sprite.texture = tex
	add_child(sprite)
	var opaque_left := sprite.is_pixel_opaque(Vector2(-6, 0))
	var opaque_right := sprite.is_pixel_opaque(Vector2(6, 0))
	var state := str(tex.call("kotlin_state"))
	print("PHYSICS_VIRTUALS texture=", state, " minimum=", minimum, " sprite_rect=", sprite.get_rect(), " opaque=", opaque_left, "/", opaque_right, " alpha=", tex.has_alpha())
	_check(minimum == Vector2(24, 16) and tex.get_width() == 24 and tex.get_height() == 16 and sprite.get_rect() == Rect2(-12, -8, 24, 16), "the engine did not size the Kotlin texture: %s %s" % [str(minimum), str(sprite.get_rect())])
	_check(opaque_left and not opaque_right and tex.has_alpha(), "Sprite2D.is_pixel_opaque did not ask the Kotlin texture: %s/%s" % [str(opaque_left), str(opaque_right)])
	_check(state == "script=KotlinTexture sized=true opaque=true draws=true rect=48x32 alpha=1.0 canvas=true local=0", "TextureRect's draw did not reach _draw_rect: %s" % state)
	tex.resource_local_to_scene = true
	var holder := Sprite2D.new()
	holder.texture = tex
	var packed := PackedScene.new()
	_check(packed.pack(holder) == OK, "pack failed")
	var copy := packed.instantiate() as Sprite2D
	var copied: Texture2D = copy.texture
	var copied_state := str(copied.call("kotlin_state")) if copied != null and copied.has_method("kotlin_state") else "none"
	print("PHYSICS_VIRTUALS local_copy=", copied_state, " same=", copied == tex)
	_check(copied != null and copied != tex and copied_state.ends_with(" local=1") and str(tex.call("kotlin_state")).ends_with(" local=0"), "the per-scene copy did not run _setup_local_to_scene: %s" % copied_state)
	copy.free()
	holder.free()
	sprite.free()
	rect.free()

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("PHYSICS_VIRTUALS_FAIL ", detail)
