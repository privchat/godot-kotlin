extends SceneTree

const SCRIPT := "res://scripts/kotlin_input_action_bindings.kt"
const ACTION := &"r141_操作"
const NEIGHBOR := &"r141_邻居"

func _initialize() -> void:
	run.call_deferred()


func key(code: Key = KEY_K, device: int = 16) -> InputEventKey:
	var event := InputEventKey.new()
	event.device = device
	event.physical_keycode = code
	event.shift_pressed = true
	return event


func mouse() -> InputEventMouseButton:
	var event := InputEventMouseButton.new()
	event.device = 32
	event.button_index = MOUSE_BUTTON_XBUTTON1
	return event


func joy() -> InputEventJoypadButton:
	var event := InputEventJoypadButton.new()
	event.device = 0
	event.button_index = JOY_BUTTON_Y
	return event


func axis(value: float = -0.875) -> InputEventJoypadMotion:
	var event := InputEventJoypadMotion.new()
	event.device = 0
	event.axis = JOY_AXIS_RIGHT_Y
	event.axis_value = value
	return event


func seed_action() -> Array:
	for event in [key(), mouse(), joy(), axis()]:
		InputMap.action_add_event(ACTION, event)
	return InputMap.action_get_events(ACTION).map(func(event): return event.get_instance_id())


func ids_match(action: StringName, ids: Array) -> bool:
	var events := InputMap.action_get_events(action)
	return events.map(func(event): return event.get_instance_id()) == ids


func same_bindings(action: StringName) -> bool:
	var rows := InputMap.action_get_events(action)
	return rows.size() == 4 and rows.get_typed_class_name() == &"InputEvent" \
		and rows[0] is InputEventKey and rows[0].device == 16 \
		and rows[0].physical_keycode == KEY_K and rows[0].shift_pressed \
		and rows[1] is InputEventMouseButton and rows[1].device == 32 \
		and rows[1].button_index == MOUSE_BUTTON_XBUTTON1 \
		and rows[2] is InputEventJoypadButton and rows[2].device == 0 \
		and rows[2].button_index == JOY_BUTTON_Y \
		and rows[3] is InputEventJoypadMotion and rows[3].device == 0 \
		and rows[3].axis == JOY_AXIS_RIGHT_Y and rows[3].axis_value == -0.875


func reject_changes(actor: Resource, ids: Array) -> Dictionary:
	var bad := InputEventAction.new()
	var custom := key(KEY_J)
	var attached := GDScript.new()
	attached.source_code = "extends InputEventKey\n"
	var compiled := attached.reload() == OK
	if compiled:
		custom.set_script(attached)
	var missing: bool = actor.call("clear_action", &"r141_missing") == false \
		and actor.call("capture_action", &"r141_missing") == false
	var invalid: bool = actor.call("install_pair", ACTION, 0.4, key(KEY_H), bad) == false \
		and actor.call("install_pair", ACTION, NAN, key(KEY_H), joy()) == false \
		and actor.call("install_pair", ACTION, 0.45, key(KEY_H), axis(INF)) == false \
		and actor.call("install_pair", ACTION, 0.45, key(KEY_H, 0), key(KEY_H, 16)) == false \
		and compiled and actor.call("install_pair", ACTION, 0.45, key(KEY_H), custom) == false
	var active := true
	Input.action_press(ACTION, 0.8)
	active = actor.call("clear_action", ACTION) == false and Input.is_action_pressed(ACTION) and ids_match(ACTION, ids)
	Input.action_release(ACTION)
	var thread := Thread.new()
	var worker := thread.start(func(): return actor.call("clear_action", ACTION)) == OK
	if worker:
		worker = thread.wait_to_finish() == false
	return {"invalid": invalid and missing and ids_match(ACTION, ids)
		and InputMap.action_get_deadzone(ACTION) == 0.5, "active": active, "worker": worker and ids_match(ACTION, ids)}


func dispatch(event: InputEvent, end: InputEvent) -> bool:
	var inactive := not Input.is_action_pressed(ACTION)
	Input.parse_input_event(event)
	Input.flush_buffered_events()
	var active := Input.is_action_pressed(ACTION)
	Input.parse_input_event(end)
	Input.flush_buffered_events()
	return inactive and active and not Input.is_action_pressed(ACTION)


func real_inputs() -> bool:
	var down_key := key()
	down_key.pressed = true
	var down_mouse := mouse()
	down_mouse.pressed = true
	var down_joy := joy()
	down_joy.pressed = true
	var keyboard := dispatch(down_key, key())
	var pointer := dispatch(down_mouse, mouse())
	var button := dispatch(down_joy, joy())
	Input.parse_input_event(axis(0.1))
	Input.flush_buffered_events()
	var below := not Input.is_action_pressed(ACTION)
	var stick := dispatch(axis(-0.875), axis(0.0))
	return keyboard and pointer and button and below and stick


func all_gone(ids: Array) -> bool:
	return ids.all(func(id): return not is_instance_id_valid(id))


func release_actor(reference: WeakRef, original: Array) -> bool:
	for attempt in range(10):
		if reference.get_ref() == null and all_gone(original):
			return true
		if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
			var gc := Node.new()
			gc.set_script(load("res://scripts/BuildProfileLifetime.cs"))
			gc.call("CollectWrappers")
			gc.free()
		await process_frame
	return reference.get_ref() == null and all_gone(original)


func run() -> void:
	var script := load(SCRIPT) as Script
	var actor := script.new() as Resource if script and script.can_instantiate() else null
	if actor == null or InputMap.has_action(ACTION) or InputMap.has_action(NEIGHBOR):
		print("INPUT_ACTION_BINDINGS_RESULT failures=1")
		quit(1)
		return
	var baseline := InputMap.get_actions()
	InputMap.add_action(ACTION, 0.5)
	InputMap.add_action(NEIGHBOR, 0.375)
	InputMap.action_add_event(NEIGHBOR, key(KEY_Z))
	var neighbor_id: int = InputMap.action_get_events(NEIGHBOR)[0].get_instance_id()
	var original := seed_action()
	var native_names: Array[StringName] = InputMap.get_actions()
	var typed_names: Array = actor.call("action_names")
	var named: bool = typed_names == native_names and native_names.get_typed_builtin() == TYPE_STRING_NAME \
		and typed_names.all(func(name): return typeof(name) == TYPE_STRING_NAME) \
		and typed_names.has(ACTION) and actor.call("legacy_match", ACTION) == true
	var captured: bool = actor.call("capture_action", ACTION) == true and same_bindings(ACTION) \
		and actor.call("captured_deadzone") == 0.5
	var copies: Array = actor.call("captured_ids")
	captured = captured and copies.size() == 4 and copies.all(func(id): return not original.has(id))
	var refusals := reject_changes(actor, original)
	InputMap.action_get_events(ACTION)[0].physical_keycode = KEY_G
	InputMap.erase_action(ACTION)
	InputMap.add_action(ACTION, 0.25)
	var installed: bool = actor.call("install_saved", ACTION) == true and same_bindings(ACTION) \
		and InputMap.action_get_deadzone(ACTION) == 0.5 and not ids_match(ACTION, copies)
	if copies.size() > 0 and is_instance_id_valid(copies[0]):
		instance_from_id(copies[0]).physical_keycode = KEY_H
	installed = installed and same_bindings(ACTION)
	var consumed := real_inputs()
	actor.call("clear_capture")
	await process_frame
	var released := all_gone(copies) and same_bindings(ACTION)
	var cleared: bool = actor.call("clear_action", ACTION) == true and InputMap.action_get_events(ACTION).is_empty() \
		and InputMap.action_get_deadzone(ACTION) == 0.25
	var empty_capture: bool = actor.call("capture_action", ACTION) == true and actor.call("captured_ids").is_empty()
	InputMap.action_add_event(ACTION, joy())
	var leased_before_drop: bool = actor.call("capture_action", ACTION) == true
	var last_copy: Array = actor.call("captured_ids")
	InputMap.erase_action(ACTION)
	leased_before_drop = leased_before_drop and last_copy.size() == 1 and is_instance_id_valid(last_copy[0])
	var neighbor := InputMap.action_get_deadzone(NEIGHBOR) == 0.375 and ids_match(NEIGHBOR, [neighbor_id])
	InputMap.erase_action(NEIGHBOR)
	var restored := InputMap.get_actions() == baseline
	var actor_ref: WeakRef = weakref(actor)
	actor = null
	var cleanup: bool = await release_actor(actor_ref, original + last_copy) and leased_before_drop
	var passed: bool = named and captured and refusals.invalid and refusals.active and refusals.worker \
		and installed and consumed and released and cleared and empty_capture and neighbor and restored and cleanup
	print("INPUT_ACTION_BINDINGS_SHARED names=", named, " captured=", captured, " invalid=", refusals.invalid,
		" active=", refusals.active, " worker=", refusals.worker, " installed=", installed, " dispatched=", consumed,
		" released=", released, " cleared=", cleared and empty_capture, " isolated=", neighbor and restored, " cleanup=", cleanup)
	print("INPUT_ACTION_BINDINGS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
