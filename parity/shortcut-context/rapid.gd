extends SceneTree

const FIXTURE := "res://scripts/kotlin_shortcut_tooltip.kt"


class Gate extends Control:
	var pending: Callable

	func _shortcut_input(event: InputEvent) -> void:
		if event.is_pressed() and pending.is_valid():
			pending.call()
			pending = Callable()

var hits := 0
var mutations := 0
var target: Button
var fixture: Node
var shortcut := Shortcut.new()
var bag := Control.new()
var other := Control.new()


func _initialize() -> void:
	_run.call_deferred()


func _install() -> void:
	target = Button.new()
	target.name = "Action"
	target.shortcut_feedback = false
	root.add_child(target)
	fixture.call("bind", target, shortcut)
	target.pressed.connect(func(): hits += 1)


func _mutate(action: String) -> void:
	mutations += 1
	match action:
		"disable":
			target.set_process_shortcut_input(false)
		"pause":
			target.process_mode = Node.PROCESS_MODE_DISABLED
		"move":
			target.reparent(other)
		"queued":
			target.queue_free()
		"panel":
			target.get_parent().queue_free()
		"replace":
			target.free()
			_install()
		"restrict":
			target.shortcut_context = other
		"close":
			var context := Control.new()
			root.add_child(context)
			target.shortcut_context = context
			context.free()


func _press() -> void:
	for down in [true, false]:
		var event := InputEventKey.new()
		event.keycode = KEY_F2
		event.pressed = down
		root.push_input(event, true)
		await process_frame


func _run() -> void:
	fixture = (load(FIXTURE) as Script).new() as Node
	root.add_child(fixture)
	root.add_child(bag)
	root.add_child(other)
	var gate := Gate.new()
	gate.shortcut_context = bag
	root.add_child(gate)
	var field := Control.new()
	field.focus_mode = Control.FOCUS_ALL
	bag.add_child(field)
	var key := InputEventKey.new()
	key.keycode = KEY_F2
	fixture.call("rebind", shortcut, key)
	for action in ["control", "disable", "pause", "move", "queued", "panel", "replace", "restrict", "close"]:
		_install()
		if action == "panel":
			var panel := Control.new()
			root.add_child(panel)
			target.reparent(panel)
		field.grab_focus()
		await process_frame
		hits = 0
		mutations = 0
		gate.pending = _mutate.bind(action)
		await _press()
		var first := hits
		if action in ["queued", "panel"]:
			if is_instance_valid(target):
				quit(2)
				return
			_install()
		target.shortcut_context = null
		target.process_mode = Node.PROCESS_MODE_INHERIT
		target.set_process_shortcut_input(true)
		await _press()
		print("RAPID ", action, " mutations=", mutations, " first=", first, " fresh=", hits - first)
		target.free()
	quit()
