extends Node2D

# P5-17 — matrix 1.15: engine virtuals reach Kotlin by name. The Kotlin node is added to the tree (ENTER_TREE, READY),
# receives a custom notification, a key event pushed through the viewport (Input.parse_input_event → _input →
# _shortcut_input → _unhandled_key_input → _unhandled_input, in the engine's order), draws once, and leaves the tree.

var failures := 0

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("LIFECYCLE_FAIL ", detail)

func _ready() -> void:
	var node := Node2D.new()
	node.set_script(load("res://scripts/lifecycle_store.kt"))
	add_child(node)
	await get_tree().process_frame
	node.notification(9001)
	var key := InputEventKey.new()
	key.keycode = KEY_K
	key.physical_keycode = KEY_K
	key.pressed = true
	Input.parse_input_event(key)
	var release := key.duplicate()
	release.pressed = false
	Input.parse_input_event(release)
	node.queue_redraw()
	for i in 5:
		await get_tree().process_frame
	var state := str(node.call("kotlin_state"))
	print("LIFECYCLE_STATE ", state)
	_check(state.begins_with("script=LifecycleStore notes=10,13,9001 "), "notifications: %s" % state)
	_check(state.contains(" inputs=1 ") and state.contains(" key=%d " % KEY_K), "_input: %s" % state)
	_check(state.contains(" shortcuts=1 ") and state.contains(" unhandled_keys=1 ") and state.contains(" unhandled=1 "),
		"_shortcut_input/_unhandled_key_input/_unhandled_input: %s" % state)
	_check(not state.ends_with("draws=0"), "_draw on a Node2D: %s" % state)
	_check(node.is_processing_input() and node.is_processing_unhandled_input() and node.is_processing_unhandled_key_input()
		and node.is_processing_shortcut_input(), "input processing was not turned on for the declared callbacks")
	remove_child(node)
	_check(str(node.call("kotlin_state")).begins_with("script=LifecycleStore notes=10,13,9001,11 "), "EXIT_TREE: %s" % node.call("kotlin_state"))
	node.free()
	print("LIFECYCLE_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "lifecycle_probe", failures)
