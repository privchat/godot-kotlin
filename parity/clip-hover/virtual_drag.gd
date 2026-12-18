extends SceneTree

func _initialize() -> void:
	_run.call_deferred()

func _button(view: Viewport, at: Vector2, down: bool) -> void:
	var event := InputEventMouseButton.new()
	event.button_index = MOUSE_BUTTON_LEFT
	event.button_mask = MOUSE_BUTTON_MASK_LEFT if down else 0
	event.position = at
	event.global_position = at
	event.pressed = down
	view.push_input(event, true)

func _motion(view: Viewport, at: Vector2, delta: Vector2) -> void:
	var event := InputEventMouseMotion.new()
	event.button_mask = MOUSE_BUTTON_MASK_LEFT if delta != Vector2.ZERO else 0
	event.position = at
	event.global_position = at
	event.relative = delta
	view.push_input(event, true)

func _run() -> void:
	var script := load("res://scripts/control_virtuals.kt")
	for mode in ["normal", "clipped", "restore", "refuse", "replace", "move"]:
		var view := SubViewport.new()
		view.size = Vector2i(480, 260)
		root.add_child(view)
		view.notify_mouse_entered()
		var source: Control = script.new()
		var receiver: Control = script.new()
		var other: Control = script.new()
		var host := Control.new()
		host.position = Vector2(220, 30)
		host.rotation_degrees = 90
		host.size = Vector2(80, 60)
		receiver.position = Vector2(40, 10)
		other.position = Vector2(160, 100)
		other.hide()
		for node in [source, receiver, other]:
			node.size = Vector2(100, 100)
		view.add_child(source)
		view.add_child(other)
		view.add_child(host)
		host.add_child(receiver)
		await process_frame
		var start := Vector2(20, 30)
		var end := Vector2(195.5, 145.5)
		_motion(view, start, Vector2.ZERO)
		_button(view, start, true)
		_motion(view, end, end - start)
		var ready := view.gui_is_dragging() and view.gui_get_hovered_control() == receiver
		if mode == "refuse":
			receiver.call("kotlin_refuse_drops")
		if mode != "normal" and mode != "refuse":
			host.clip_contents = true
		other.visible = mode == "replace" or mode == "move"
		await process_frame
		await process_frame
		if mode == "restore":
			host.clip_contents = false
		if mode == "move":
			end += Vector2(5, 5)
			_motion(view, end, Vector2(5, 5))
		_button(view, end, false)
		var settled := not view.gui_is_dragging()
		print("VIRTUAL ", mode, " ready=", ready, " settled=", settled, " src=", source.call("kotlin_drag_state"),
			" dst=", receiver.call("kotlin_drag_state"), " other=", other.call("kotlin_drag_state"))
		view.free()
		await process_frame
	quit()
