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
	await _series(script, false)
	await _series(script, true)
	quit()

func _window(view: SubViewport, origin: Vector2i) -> Window:
	var panel := Window.new()
	panel.borderless = true
	panel.position = origin
	panel.size = Vector2i(240, 240)
	view.add_child(panel)
	return panel

func _series(script: Resource, embedded: bool) -> void:
	var modes := ["normal", "clipped", "restore", "refuse", "replace", "move", "shift", "ignore", "scale", "ignore_now", "reenable", "shrink", "shift_out"]
	if "--mirror" in OS.get_cmdline_user_args():
		modes.append_array(["mirror", "mirror_out", "mirror_restore"])
	if embedded:
		modes.append_array(["hide_window", "move_window", "shift_window", "shrink_window"])
	for mode in modes:
		var view := SubViewport.new()
		view.size = Vector2i(480, 260)
		root.add_child(view)
		view.notify_mouse_entered()
		var from_view: Viewport = view
		var to_view: Viewport = view
		if embedded:
			view.size = Vector2i(600, 320)
			view.gui_embed_subwindows = true
			from_view = _window(view, Vector2i(10, 20))
			to_view = _window(view, Vector2i(300, 40))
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
		from_view.add_child(source)
		to_view.add_child(other)
		to_view.add_child(host)
		host.add_child(receiver)
		await process_frame
		var start := Vector2(20, 30)
		var end := Vector2(195.5, 145.5)
		if embedded:
			start += Vector2(10, 20)
			end += Vector2(300, 40)
		_motion(view, start, Vector2.ZERO)
		_button(view, start, true)
		_motion(view, end, end - start)
		var ready := view.gui_is_dragging() and to_view.gui_get_hovered_control() == receiver
		if embedded:
			ready = ready and (from_view as Window).is_embedded() and (to_view as Window).is_embedded()
			ready = ready and (from_view as Window).position == Vector2i(10, 20) and (to_view as Window).position == Vector2i(300, 40)
		if mode == "refuse":
			receiver.call("kotlin_refuse_drops")
		if mode == "hide_window":
			(to_view as Window).hide()
		elif mode == "move_window":
			(to_view as Window).position = Vector2i(250, 40)
		elif mode == "shift_window":
			(to_view as Window).position += Vector2i(10, 20)
		elif mode == "shift":
			host.position += Vector2(10, 20)
		elif mode == "shift_out":
			host.position += Vector2(0, 80)
		elif mode == "shrink":
			receiver.size = Vector2(70, 100)
		elif mode == "shrink_window":
			(to_view as Window).size = Vector2i(180, 240)
		elif mode in ["ignore", "reenable"]:
			receiver.mouse_filter = Control.MOUSE_FILTER_IGNORE
		elif mode.begins_with("mirror"):
			if mode == "mirror":
				receiver.pivot_offset = Vector2(50, 50)
			receiver.scale = Vector2(-1, 1)
		elif mode == "scale":
			receiver.scale = Vector2(2, 0.5)
		elif mode not in ["normal", "refuse", "ignore_now"]:
			host.clip_contents = true
		other.visible = mode == "replace" or mode == "move"
		await process_frame
		await process_frame
		if mode == "hide_window":
			ready = ready and not (to_view as Window).visible
		if mode == "move_window":
			var window := to_view as Window
			ready = ready and window.position == Vector2i(250, 40) and not Rect2(window.position, window.size).has_point(end)
		if mode == "shrink":
			# _has_point still claims 100x100 even though the local x exceeds the new size.
			ready = ready and receiver.size == Vector2(70, 100)
		if mode == "shift_window":
			ready = ready and (to_view as Window).position == Vector2i(310, 60)
		if mode.begins_with("mirror"):
			var point := end - (Vector2(300, 40) if embedded else Vector2.ZERO)
			var local := receiver.get_global_transform_with_canvas().affine_inverse() * point
			var expected := Vector2(24.5 if mode == "mirror" else -75.5, 14.5)
			ready = ready and local.distance_to(expected) < 0.001 and view.gui_is_dragging()
			if mode == "mirror_restore":
				receiver.pivot_offset = Vector2(50, 50)
				var restored := receiver.get_global_transform_with_canvas().affine_inverse() * point
				ready = ready and restored.distance_to(Vector2(24.5, 14.5)) < 0.001
		if mode == "ignore_now":
			receiver.mouse_filter = Control.MOUSE_FILTER_IGNORE
		if mode == "reenable":
			receiver.mouse_filter = Control.MOUSE_FILTER_STOP
		if mode == "shrink_window":
			ready = ready and (to_view as Window).size == Vector2i(180, 240)
		if mode == "restore":
			host.clip_contents = false
		if mode == "move":
			end += Vector2(5, 5)
			_motion(view, end, Vector2(5, 5))
		_button(view, end, false)
		var settled := not view.gui_is_dragging()
		print("EMBEDDED " if embedded else "VIRTUAL ", mode, " ready=", ready, " settled=", settled, " src=", source.call("kotlin_drag_state"),
			" dst=", receiver.call("kotlin_drag_state"), " other=", other.call("kotlin_drag_state"))
		view.free()
		await process_frame
