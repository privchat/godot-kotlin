extends Node

# P5-129 — matrix 1.15: two virtuals reached through their engine callers, not called from GDScript.
# `_integrate_forces` is called by the 2D physics server each step on a RigidBody2D whose script defines it; the
# Kotlin body sets the velocity through the PhysicsDirectBodyState2D it receives, and the body moves with it.
# `_input_event` is called by the viewport's physics-object picking for a mouse press over a pickable Area2D.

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
	body.free()
	area.free()
	print("PHYSICS_VIRTUALS_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "physics_virtuals_probe", failures)

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("PHYSICS_VIRTUALS_FAIL ", detail)
