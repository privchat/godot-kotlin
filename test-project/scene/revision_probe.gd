extends Node

func _ready() -> void:
	var actor := Node2D.new()
	actor.set_script(load("res://scripts/player.kt"))
	add_child(actor)
	var actual: String = actor.call("kotlin_ping")
	var expected := OS.get_environment("GODOT_KOTLIN_EXPECT_PING")
	var failures := 0 if not expected.is_empty() and actual == expected else 1
	print("REVISION_VALUE=", actual)
	actor.free()
	await get_tree().process_frame
	await get_tree().process_frame
	print("REVISION_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)
