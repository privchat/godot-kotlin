extends SceneTree

const FIXTURE := "res://scripts/kotlin_shortcut_tooltip.kt"
const OUTSIDE := Vector2(400, 225)


class CustomButton extends Button:
	var suppress := false

	func _make_custom_tooltip(for_text: String) -> Object:
		var label := Label.new()
		label.text = "Custom: " + for_text
		label.visible = not suppress
		return label


func _initialize() -> void:
	_run.call_deferred()


func _move(point: Vector2) -> void:
	var event := InputEventMouseMotion.new()
	event.device = 512
	event.window_id = root.get_window_id()
	event.position = root.get_final_transform() * point
	event.global_position = event.position
	event.relative = Vector2(4, 4)
	Input.parse_input_event(event)
	Input.flush_buffered_events()


func _panel(button: Button) -> PopupPanel:
	for child in button.get_children():
		if child is PopupPanel and child.visible and not child.is_queued_for_deletion():
			return child
	return null


func _text(button: Button) -> String:
	var panel := _panel(button)
	var label := panel.get_child(0) as Label if panel and panel.get_child_count() else null
	return label.text if label else ""


func _wait_for(button: Button, expected: String) -> bool:
	var deadline := Time.get_ticks_msec() + 1200
	while Time.get_ticks_msec() < deadline:
		if _text(button) == expected:
			return true
		await process_frame
	return false


func _shot(button: Button, file: String) -> bool:
	await create_timer(0.15).timeout
	var panel := _panel(button)
	if not panel or not panel.get_texture():
		return false
	var image := panel.get_texture().get_image()
	return image != null and not image.is_empty() and image.save_png(OS.get_environment("KEY_TOOLTIP_LOGS").path_join(file)) == OK


func _key(code: Key, echo := false) -> void:
	for down in [true, false]:
		var event := InputEventKey.new()
		event.keycode = code
		event.pressed = down
		event.echo = down and echo
		root.push_input(event, true)
		await process_frame


func _exercise_shortcuts(fixture: Node) -> bool:
	var target := Button.new()
	target.shortcut_feedback = false
	root.add_child(target)
	var counts: Array[int] = [0]
	target.pressed.connect(func(): counts[0] += 1)
	var samples: Array[int] = []
	var old := InputEventKey.new()
	old.keycode = KEY_F2
	var next := InputEventKey.new()
	next.keycode = KEY_F3
	var shortcut := Shortcut.new()
	fixture.call("rebind", shortcut, old)
	fixture.call("bind", target, shortcut)
	await process_frame
	await _key(KEY_F2)
	samples.append(counts[0])
	fixture.call("rebind", shortcut, next)
	await _key(KEY_F2)
	samples.append(counts[0])
	await _key(KEY_F3)
	samples.append(counts[0])
	await _key(KEY_F3, true)
	samples.append(counts[0])
	target.disabled = true
	await _key(KEY_F3)
	samples.append(counts[0])
	target.disabled = false
	target.hide()
	await _key(KEY_F3)
	samples.append(counts[0])
	target.show()
	fixture.call("mutate", target, "hide")
	await _key(KEY_F3)
	samples.append(counts[0])
	fixture.call("mutate", target, "clear")
	await _key(KEY_F3)
	samples.append(counts[0])
	fixture.call("bind", target, shortcut)
	await _key(KEY_F3)
	samples.append(counts[0])
	target.free()
	fixture.call("rebind", shortcut, old)
	await _key(KEY_F2)
	samples.append(counts[0])
	print("KEY_TOOLTIP_KEYS counts=", samples)
	return samples == [1, 1, 2, 2, 2, 2, 3, 3, 4, 4]


func _run() -> void:
	root.gui_embed_subwindows = false
	var script := load(FIXTURE) as Script
	var fixture := script.new() as Node if script and script.can_instantiate() else null
	if fixture == null:
		quit(1)
		return
	root.add_child(fixture)
	var button := Button.new()
	button.position = Vector2(20, 20)
	button.size = Vector2(180, 60)
	button.text = "Potion"
	button.tooltip_text = "Use item"
	root.add_child(button)
	var key := InputEventKey.new()
	key.keycode = KEY_F2
	var first := Shortcut.new()
	first.resource_name = "Potion"
	fixture.call("rebind", first, key)
	fixture.call("bind", button, first)
	var initial_text := "Potion (F2)\nUse item"
	var at := button.get_global_rect().get_center()
	var supported := DisplayServer.get_name() != "headless"
	var stationary := Vector2.ZERO
	var initial := false
	if supported:
		await create_timer(0.4).timeout
		_move(at)
		initial = await _wait_for(button, initial_text)
		var popup := _panel(button)
		initial = initial and not popup.is_embedded() and not popup.has_focus() and await _shot(button, "initial.png")
		stationary = root.get_mouse_position()
	var new_key := InputEventKey.new()
	new_key.keycode = KEY_F3
	fixture.call("rebind", first, new_key)
	var raw := button.shortcut == first and first.matches_event(new_key) and not first.matches_event(key) and button.tooltip_text == "Use item"
	if not supported:
		fixture.call("mutate", button, "hide")
		var hidden := not button.shortcut_in_tooltip
		fixture.call("mutate", button, "clear")
		print("KEY_TOOLTIP_API raw=", raw, " hidden=", hidden, " cleared=", button.shortcut == null)
		var routed := await _exercise_shortcuts(fixture)
		_finish(fixture, button, raw and hidden and button.shortcut == null and routed)
		return
	var updated := await _wait_for(button, "Potion (F3)\nUse item")
	var still := stationary == root.get_mouse_position()
	print("KEY_TOOLTIP native=", initial, " raw=", raw, " updated=", updated, " stationary=", still)
	if "--expect-stale" in OS.get_cmdline_user_args():
		_finish(fixture, button, initial and raw and not updated and still and _text(button) == initial_text)
		return
	var captured := updated and await _shot(button, "updated.png")
	var second := Shortcut.new()
	second.resource_name = "Heal"
	fixture.call("rebind", second, key)
	fixture.call("bind", button, second)
	var replaced := await _wait_for(button, "Heal (F2)\nUse item")
	var panel_id := _panel(button).get_instance_id() if _panel(button) else 0
	fixture.call("rebind", first, key)
	await create_timer(0.15).timeout
	var detached := _panel(button) != null and _panel(button).get_instance_id() == panel_id
	fixture.call("mutate", button, "describe")
	var described := await _wait_for(button, "Heal (F2)\nRestore health")
	fixture.call("mutate", button, "hide")
	var plain := await _wait_for(button, "Restore health")
	captured = captured and plain and await _shot(button, "plain.png")
	var plain_id := _panel(button).get_instance_id() if _panel(button) else 0
	fixture.call("rebind", second, new_key)
	await create_timer(0.15).timeout
	var quiet := _panel(button) != null and _panel(button).get_instance_id() == plain_id
	fixture.call("mutate", button, "show")
	var shown := await _wait_for(button, "Heal (F3)\nRestore health")
	fixture.call("mutate", button, "empty")
	var key_only := await _wait_for(button, "Heal (F3)")
	captured = captured and key_only and await _shot(button, "key-only.png")
	fixture.call("mutate", button, "clear")
	await create_timer(0.2).timeout
	var cleared := _panel(button) == null
	fixture.call("bind", button, second)
	await create_timer(0.2).timeout
	var dismissed := _panel(button) == null
	still = still and stationary == root.get_mouse_position()
	print("KEY_TOOLTIP_ACTIONS replaced=", replaced, " detached=", detached, " described=", described,
		" plain=", plain, " shown=", shown, " key_only=", key_only, " cleared=", cleared,
		" dismissed=", dismissed, " captured=", captured, " stationary=", still)
	_move(OUTSIDE)
	await create_timer(0.15).timeout
	_move(at)
	var reopened := await _wait_for(button, "Heal (F3)")
	fixture.call("rebind", second, key)
	button.queue_free()
	await create_timer(0.2).timeout
	var released := not is_instance_valid(button)
	fixture.call("rebind", second, key)
	await process_frame
	_move(OUTSIDE)
	var custom := CustomButton.new()
	custom.position = Vector2(20, 20)
	custom.size = Vector2(180, 60)
	custom.tooltip_text = "Custom item"
	root.add_child(custom)
	fixture.call("bind", custom, second)
	await create_timer(0.15).timeout
	_move(at)
	var authored := await _wait_for(custom, "Custom: Custom item")
	custom.suppress = true
	fixture.call("rebind", second, new_key)
	await create_timer(0.2).timeout
	var suppressed := _panel(custom) == null
	custom.free()
	print("KEY_TOOLTIP_CUSTOM quiet=", quiet, " reopened=", reopened, " released=", released,
		" raw=", authored, " suppressed=", suppressed)
	var passed := quiet and authored and suppressed and initial and raw and updated and still and replaced and detached and described and plain and shown
	passed = passed and key_only and cleared and dismissed and captured and reopened and released
	_finish(fixture, null, await _exercise_shortcuts(fixture) and passed)


func _finish(fixture: Node, button: Button, passed: bool) -> void:
	var id := fixture.get_instance_id()
	fixture.free()
	if button:
		button.free()
	var released := not is_instance_id_valid(id) and not is_instance_valid(button)
	print("KEY_TOOLTIP_RESULT passed=", passed, " released=", released)
	quit(0 if passed and released else 1)
