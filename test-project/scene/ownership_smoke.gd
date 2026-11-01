extends Node

var failures := 0

func _ready() -> void:
	var actor := Node2D.new()
	var child := Node2D.new()
	actor.add_child(child)
	actor.set_script(load("res://scripts/player.kt"))
	add_child(actor)
	_check(actor.has_method("kotlin_use_captured"), "expected method is missing")
	actor.call("kotlin_capture_child")
	_check(actor.call("kotlin_use_captured") == 0.0, "live borrowed child did not resolve")
	child.free()
	# The Kotlin wrapper deliberately outlives its engine object. Access throws inside Kotlin,
	# and the script callback translates the exception instead of unwinding through C.
	actor.call_deferred("kotlin_use_captured")
	await get_tree().process_frame
	await get_tree().process_frame
	_check(actor.call("kotlin_ping") == "pong", "Kotlin runtime did not recover after exception")
	actor.free()
	await get_tree().process_frame
	print("OWNERSHIP_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("OWNERSHIP_FAIL: ", detail)
