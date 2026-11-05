extends Node

# P2-11 — the first game-path acceptance (NEXT_TODO P2 item 70): physics, a trigger signal and a collision, with real
# physics frames. Level: a Kotlin-scripted CharacterBody2D at x=0 (20×20) moving right at 240 px/s, an Area2D
# trigger at x=100, a StaticBody2D wall whose left face is at x=190. After the frames the body must have passed the
# trigger (the Kotlin closure heard `body_entered` exactly once) and be resting against the wall.

var failures := 0

func _ready() -> void:
	print("GAME_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	var script = ResourceLoader.load("res://scripts/runner.kt")
	_check(script != null, "A", "runner.kt did not load")
	if script == null:
		_finish()
		return
	var wall := StaticBody2D.new()
	wall.name = "Wall"
	wall.position = Vector2(200, 0)
	wall.add_child(_shape(Vector2(20, 400)))
	add_child(wall)
	var area := Area2D.new()
	area.name = "Trigger"
	area.position = Vector2(100, 0)
	area.add_child(_shape(Vector2(20, 400)))
	add_child(area)
	var runner := CharacterBody2D.new()
	runner.name = "Runner"
	runner.add_child(_shape(Vector2(20, 20)))
	runner.set_script(script)
	add_child(runner)
	# Negative control (dev.py does not set it): a stationary runner must fail every outcome check below.
	if OS.get_environment("GODOT_KOTLIN_GAME_NEGATIVE") == "1":
		runner.set("speed", 0.0)
	var connection = runner.call("kotlin_watch", area)
	_check(int(connection) > 0, "A", "kotlin_watch answered %s" % str(connection))
	for i in 120:
		await get_tree().physics_frame
	var state := str(runner.call("kotlin_state"))
	print("GAME_STATE=", state)
	_check(state.contains("frames=") and int(state.split("frames=")[1].split(" ")[0]) >= 100, "B",
		"the Kotlin _physics_process ran too few times: %s" % state)
	_check(runner.position.x > 170.0 and runner.position.x <= 181.0, "B",
		"the body stopped at x=%s, expected against the wall face (180)" % runner.position.x)
	_check(state.contains("wall=true") and state.contains("collisions_seen=true"), "B", "no wall contact was reported: %s" % state)
	_check(state.ends_with("entered=Runner;"), "C", "the trigger was heard as '%s', expected exactly one Runner" % state)
	runner.queue_free()
	area.queue_free()
	wall.queue_free()
	await get_tree().process_frame
	_finish()

func _shape(size: Vector2) -> CollisionShape2D:
	var shape := CollisionShape2D.new()
	var rect := RectangleShape2D.new()
	rect.size = size
	shape.shape = rect
	return shape

func _finish() -> void:
	print("GAME_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "game_probe", failures)

func _check(condition: bool, case: String, detail: String) -> void:
	if not condition:
		failures += 1
		print("GAME_FAIL ", case, ": ", detail)
