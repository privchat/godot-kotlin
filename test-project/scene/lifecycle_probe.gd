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
	# Matrix 1.15 — Control virtuals reached through the engine's own callers.
	var control := Control.new()
	control.set_script(load("res://scripts/control_virtuals.kt"))
	control.mouse_filter = Control.MOUSE_FILTER_STOP
	control.position = Vector2(0, 0)
	control.size = Vector2(10, 10)
	add_child(control)
	await get_tree().process_frame
	_check(control.get_combined_minimum_size() == Vector2(40, 30), "get_combined_minimum_size read %s" % str(control.get_combined_minimum_size()))
	_check(control.get_tooltip(Vector2(3, 4)) == "kotlin tip at 3,4", "get_tooltip answered %s" % control.get_tooltip(Vector2(3, 4)))
	# A press at (50,50) is outside the 10×10 rectangle but inside what `_has_point` claims, so the viewport's GUI
	# picking must route it to this control (hover is not used: a headless window never reports the mouse inside).
	for pressed in [true, false]:
		var press := InputEventMouseButton.new()
		press.button_index = MOUSE_BUTTON_LEFT
		press.pressed = pressed
		press.position = Vector2(50, 50)
		press.global_position = Vector2(50, 50)
		get_viewport().push_input(press, true)
		await get_tree().process_frame
	var cstate := str(control.call("kotlin_state"))
	print("LIFECYCLE_CONTROL ", cstate)
	_check(cstate.contains(" clicks=1 "), "a press at (50,50), outside the rect but inside _has_point, was not routed here: %s" % cstate)
	_check(not cstate.contains("size=0 ") and not cstate.contains("tooltip=0 ") and not cstate.contains("point=0 "),
		"an engine-side caller did not reach Kotlin: %s" % cstate)
	control.free()
	print("LIFECYCLE_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "lifecycle_probe", failures)
