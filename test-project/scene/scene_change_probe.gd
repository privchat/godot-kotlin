extends Node2D

# P2-16 — the calling side of a whole-scene change. A Kotlin script (switcher.kt) on the child node asks the tree to
# change to scene_change_target.tscn; this scene is then freed, and the target scene checks and reports.

func _ready() -> void:
	print("SCENE_CHANGE_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	await get_tree().process_frame
	var caller := $Caller
	# Negative control (dev.py does not set it): a scene that does not exist must fail the probe by itself.
	var target := "res://scene/scene_change_target.tscn"
	if OS.get_environment("GODOT_KOTLIN_SCENE_NEGATIVE") == "1":
		target = "res://scene/no_such_scene.tscn"
	var error = caller.call("kotlin_switch", target)
	print("SCENE_CHANGE_REQUESTED error=", error)
	if int(error) != OK:
		print("SCENE_CHANGE_FAIL A: change_scene_to_packed answered %s" % str(error))
		print("SCENE_CHANGE_RESULT failures=1")
		preload("res://scene/probe_result.gd").finish(get_tree(), "scene_change_probe", 1)
