extends SceneTree

const FIXTURE := "res://scripts/kotlin_shortcut_tooltip.kt"


class Gate extends Control:
	var pending: Callable

	func _shortcut_input(event: InputEvent) -> void:
		if event.is_pressed() and pending.is_valid():
			pending.call()
			pending = Callable()


var hits := Vector3i.ZERO
var bars: Array[ColorRect] = []


func _initialize() -> void:
	_run.call_deferred()


func _focus(parent: Node) -> Control:
	var field := Control.new()
	field.focus_mode = Control.FOCUS_ALL
	parent.add_child(field)
	return field


func _target(fixture: Node, shortcut: Shortcut, context: Node, slot: int) -> Button:
	var target := Button.new()
	target.text = ["Bag", "Skills", "Global"][slot]
	target.position = Vector2(12, 12 + 74 * slot)
	target.size = Vector2(100, 50)
	target.shortcut_feedback = false
	root.add_child(target)
	target.shortcut_context = context
	fixture.call("bind", target, shortcut)
	target.pressed.connect(func(): hits[slot] += 1)
	return target


func _press(step: String, expected: Vector3i, capture := true) -> bool:
	for down in [true, false]:
		var event := InputEventKey.new()
		event.keycode = KEY_F2
		event.pressed = down
		root.push_input(event, true)
		await process_frame
	print("CONTEXT_UI step=", step, " hits=", hits)
	if hits != expected:
		return false
	if not capture or DisplayServer.get_name() == "headless":
		return true
	for i in range(3):
		bars[i].size.x = hits[i] * 40
	await process_frame
	await RenderingServer.frame_post_draw
	var image := root.get_texture().get_image()
	return image != null and image.save_png(OS.get_environment("CONTEXT_UI_LOGS").path_join(step + ".png")) == OK


func _run() -> void:
	var original := "--expect-stale" in OS.get_cmdline_user_args()
	var fixture := (load(FIXTURE) as Script).new() as Node
	root.add_child(fixture)
	var bag := _focus(root)
	var child := _focus(bag)
	var skills := _focus(root)
	var other := _focus(root)
	var gate := Gate.new()
	gate.shortcut_context = bag
	root.add_child(gate)
	var shortcut := Shortcut.new()
	var key := InputEventKey.new()
	key.keycode = KEY_F2
	fixture.call("rebind", shortcut, key)
	var fallback := _target(fixture, shortcut, null, 2)
	var a := _target(fixture, shortcut, bag, 0)
	var b := _target(fixture, shortcut, skills, 1)
	for i in range(3):
		var bar := ColorRect.new()
		bar.position = Vector2(132, 20 + i * 74)
		bar.size = Vector2(0, 32)
		bar.color = [Color.RED, Color.GREEN, Color.BLUE][i]
		root.add_child(bar)
		bars.append(bar)
	await process_frame
	child.grab_focus()
	var ok := await _press("child", Vector3i(1, 0, 0))
	skills.grab_focus()
	ok = await _press("self", Vector3i(1, 1, 0)) and ok
	other.grab_focus()
	ok = await _press("outside", Vector3i(1, 1, 1)) and ok
	skills.free()
	await process_frame
	var removed := Vector3i(1, 2, 1) if original else Vector3i(1, 1, 2)
	ok = await _press("removed", removed) and ok
	fixture.call("mutate", a, "clear")
	fixture.call("mutate", b, "clear")
	child.grab_focus()
	# The global action has been queued when another handler narrows its scope.
	gate.pending = func(): fallback.shortcut_context = other
	var rebound := removed + Vector3i(0, 0, int(original))
	ok = await _press("restricted", rebound, false) and ok
	ok = ok and fallback.shortcut_context == other and not gate.pending.is_valid()
	other.grab_focus()
	ok = await _press("rebound", rebound + Vector3i(0, 0, 1)) and ok
	fallback.shortcut_context = null
	child.grab_focus()
	ok = await _press("global", rebound + Vector3i(0, 0, 2), false) and ok
	for item in [a, b, fallback, gate, bag, other, fixture]:
		item.free()
	for bar in bars:
		bar.free()
	bars.clear()
	await process_frame
	var released := not is_instance_valid(a) and not is_instance_valid(b) and not is_instance_valid(fallback) and not is_instance_valid(fixture)
	print("CONTEXT_UI_RESULT passed=", ok, " released=", released)
	quit(0 if ok and released else 1)
