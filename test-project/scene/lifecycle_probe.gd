extends Node2D

# P5-17 — matrix 1.15: engine virtuals reach Kotlin by name. The Kotlin node is added to the tree (ENTER_TREE, READY),
# receives a custom notification, a key event pushed through the viewport (Input.parse_input_event → _input →
# _shortcut_input → _unhandled_key_input → _unhandled_input, in the engine's order), draws once, and leaves the tree.

var failures := 0

func _drag(from: Vector2, to: Vector2) -> void:
	var press := InputEventMouseButton.new()
	press.button_index = MOUSE_BUTTON_LEFT
	press.button_mask = MOUSE_BUTTON_MASK_LEFT
	press.pressed = true
	press.position = from
	press.global_position = from
	get_viewport().push_input(press, true)
	await get_tree().process_frame
	var last := from
	for point in [from + Vector2(20, 0), to - Vector2(10, 0), to]:
		var motion := InputEventMouseMotion.new()
		motion.button_mask = MOUSE_BUTTON_MASK_LEFT
		motion.position = point
		motion.global_position = point
		motion.relative = point - last
		last = point
		get_viewport().push_input(motion, true)
		await get_tree().process_frame
	var release := InputEventMouseButton.new()
	release.button_index = MOUSE_BUTTON_LEFT
	release.pressed = false
	release.position = to
	release.global_position = to
	get_viewport().push_input(release, true)
	await get_tree().process_frame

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
	# Matrix 1.15 (P5-101) — drag and drop through the viewport: source and target are both Kotlin Controls, and
	# every step is the engine's own (Viewport::_gui_input_event → Control::get_drag_data / can_drop_data / drop_data).
	var source := Control.new()
	source.set_script(load("res://scripts/control_virtuals.kt"))
	source.position = Vector2(0, 0)
	source.size = Vector2(100, 100)
	var target := Control.new()
	target.set_script(load("res://scripts/control_virtuals.kt"))
	target.position = Vector2(300, 0)
	target.size = Vector2(100, 100)
	var refuser := Control.new()
	refuser.set_script(load("res://scripts/control_virtuals.kt"))
	refuser.position = Vector2(600, 0)
	refuser.size = Vector2(100, 100)
	for c in [source, target, refuser]:
		c.mouse_filter = Control.MOUSE_FILTER_STOP
		add_child(c)
	refuser.call("kotlin_refuse_drops")
	await get_tree().process_frame
	await _drag(Vector2(20, 30), Vector2(350, 40))
	var src_state := str(source.call("kotlin_drag_state"))
	var dst_state := str(target.call("kotlin_drag_state"))
	print("LIFECYCLE_DRAG source=", src_state, " target=", dst_state)
	_check(src_state.begins_with("drag=1 "), "the drag did not ask the Kotlin source for its data: %s" % src_state)
	# The payload is the source's answer for the press position; the drop position is the viewport's own record of
	# where the mouse is over the target (`gui.drag_mouse_over_pos`), which a headless window does not pin, so only
	# its presence is asserted.
	_check(dst_state.contains("dropped=payload@20,30->") and not dst_state.contains("checks=0 "),
		"the drop did not reach the Kotlin target with the payload: %s" % dst_state)
	await _drag(Vector2(20, 30), Vector2(650, 40))
	var ref_state := str(refuser.call("kotlin_drag_state"))
	_check(ref_state.ends_with("dropped=") and not ref_state.contains("checks=0 "), "a refused drop was delivered: %s" % ref_state)
	_check(str(source.call("kotlin_drag_state")).begins_with("drag=2 "), "the second drag did not ask the source: %s" % source.call("kotlin_drag_state"))
	for c in [source, target, refuser]:
		c.free()
	await _object_and_widget_virtuals()
	print("LIFECYCLE_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "lifecycle_probe", failures)

# P5-146 — matrix 1.15: Object, BaseButton and Range virtuals reached through their engine callers, each compared with
# what the engine itself reports (a plain object's default string, the signals the same change emits).
func _object_and_widget_virtuals() -> void:
	var holder := Node.new()
	holder.set_script(load("res://scripts/object_virtuals.kt"))
	var plain := Node.new()
	var text := str(holder)
	var listed := {}
	for entry in holder.get_property_list():
		if entry["name"] == "kotlin_speed":
			listed = entry
	var can_revert := holder.property_can_revert("kotlin_speed")
	var cannot := holder.property_can_revert("not_a_property")
	var revert = holder.property_get_revert("kotlin_speed")
	print("LIFECYCLE_OBJECT str=", text, " plain=", str(plain).begins_with("<Node#"), " listed=", listed, " revert=", can_revert, "/", cannot, "/", revert,
		" state=", holder.call("kotlin_state"))
	_check(text == "ObjectVirtuals(asked=1)" and str(plain).begins_with("<Node#"), "str() did not ask _to_string: %s" % text)
	_check(listed.get("type") == TYPE_FLOAT and listed.get("usage") == PROPERTY_USAGE_DEFAULT, "get_property_list did not carry the script's entry: %s" % str(listed))
	_check(can_revert and not cannot and typeof(revert) == TYPE_FLOAT and revert == 2.5, "property_can_revert/get_revert answered %s/%s/%s" % [can_revert, cannot, revert])
	# P5-151 — `_validate_property` through the engine's own caller (Object::get_property_list validates each native
	# entry with the script instance last): a changed copy lands, a malformed answer leaves the entry as on a plain Node.
	var described := {}
	var priority := {}
	for entry in holder.get_property_list():
		if entry["name"] == "editor_description":
			described = entry
		elif entry["name"] == "process_priority":
			priority = entry
	var plain_priority := {}
	for entry in plain.get_property_list():
		if entry["name"] == "process_priority":
			plain_priority = entry
	print("LIFECYCLE_VALIDATE described=", described.get("usage"), "/", described.get("hint_string"), " priority_same=", priority == plain_priority)
	_check(described.get("usage") == PROPERTY_USAGE_STORAGE and described.get("hint_string") == "kotlin-validated",
		"_validate_property did not change editor_description: %s" % str(described))
	_check(not priority.is_empty() and priority == plain_priority, "a malformed _validate_property answer changed process_priority: %s vs %s" % [str(priority), str(plain_priority)])
	holder.free()
	plain.free()
	var layer := CanvasLayer.new()
	add_child(layer)
	var button := Button.new()
	button.set_script(load("res://scripts/button_virtuals.kt"))
	button.toggle_mode = true
	button.position = Vector2(10, 10)
	button.size = Vector2(120, 40)
	layer.add_child(button)
	var signals := []
	button.pressed.connect(func() -> void: signals.append("pressed"))
	button.toggled.connect(func(on: bool) -> void: signals.append("toggled:%s" % on))
	await get_tree().process_frame
	for click in 2:
		for down in [true, false]:
			var event := InputEventMouseButton.new()
			event.button_index = MOUSE_BUTTON_LEFT
			event.position = Vector2(40, 25)
			event.pressed = down
			if down:
				event.button_mask = MOUSE_BUTTON_MASK_LEFT
			get_viewport().push_input(event, true)
			await get_tree().process_frame
	var bstate := str(button.call("kotlin_state"))
	print("LIFECYCLE_BUTTON ", bstate, " signals=", signals)
	_check(bstate == "script=ButtonVirtuals presses=2 toggles=on;off;" and signals == ["toggled:true", "pressed", "toggled:false", "pressed"],
		"two clicks on the toggle button reached _pressed/_toggled as %s (signals %s)" % [bstate, str(signals)])
	var slider := HSlider.new()
	slider.set_script(load("res://scripts/range_virtuals.kt"))
	slider.max_value = 100
	layer.add_child(slider)
	var moved := []
	slider.value_changed.connect(func(v: float) -> void: moved.append(int(v)))
	slider.value = 30
	slider.value = 30
	slider.value = 70
	var rstate := str(slider.call("kotlin_state"))
	print("LIFECYCLE_RANGE ", rstate, " signals=", moved)
	_check(rstate == "script=RangeVirtuals changes=30;70;" and moved == [30, 70], "Range._value_changed answered %s (signals %s)" % [rstate, str(moved)])
	layer.free()
