extends Node2D

# P2-16 — the receiving side: this scene is current after the Kotlin-requested change, the caller scene is gone, and
# the Kotlin script mounted here came up with this scene's exported value.

var failures := 0

func _ready() -> void:
	await get_tree().process_frame
	var tree := get_tree()
	_check(tree.current_scene == self, "B", "the current scene is %s, not the target" % str(tree.current_scene))
	_check(tree.root.get_node_or_null("SceneChangeProbe") == null, "B", "the calling scene is still in the tree")
	var arrived := $Arrived
	var state := str(arrived.call("kotlin_state"))
	print("SCENE_CHANGE_TARGET=", state)
	_check(state == "script=Switcher role=target ready=1", "C", "the Kotlin script in the new scene answered %s" % state)
	print("SCENE_CHANGE_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(tree, "scene_change_probe", failures)

func _check(condition: bool, case: String, detail: String) -> void:
	if not condition:
		failures += 1
		print("SCENE_CHANGE_FAIL ", case, ": ", detail)
