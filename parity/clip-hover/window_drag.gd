extends SceneTree

var native := false
var container: Viewport
var passed := true
var ids := []

func _initialize() -> void:
	_run.call_deferred()

func _send(source: Window, over: Window, point: Vector2, action: String) -> void:
	var event: InputEventMouse
	if action in ["press", "release"]:
		var button := InputEventMouseButton.new()
		button.button_index = MOUSE_BUTTON_LEFT
		button.pressed = action == "press"
		event = button
	else:
		var movement := InputEventMouseMotion.new()
		movement.relative = point + Vector2(over.position - source.position) - Vector2(20, 30) if action == "drag" else Vector2.ZERO
		event = movement
	event.button_mask = MOUSE_BUTTON_MASK_LEFT if action in ["press", "drag"] else 0
	event.position = point
	if native:
		# Device 512 updates only the passive engine's window under the synthetic pointer.
		# The source retains the drag. Deliver its captured events in source coordinates.
		event.window_id = over.get_window_id()
		event.device = 512
		event.global_position = point
		if action != "release":
			Input.parse_input_event(event)
			Input.flush_buffered_events()
		if action in ["drag", "release"]:
			var captured := event.duplicate() as InputEventMouse
			captured.window_id = source.get_window_id()
			captured.position = point + Vector2(over.position - source.position)
			captured.global_position = captured.position
			source.push_input(captured, true)
	else:
		event.position += Vector2(over.position)
		event.global_position = event.position
		container.push_input(event, true)

func _panel(offset: Vector2i, passive := false) -> Window:
	var panel := Window.new()
	panel.borderless = true
	panel.unfocusable = native or passive
	panel.size = Vector2i(160, 160)
	panel.position = offset + (root.position if native else Vector2i.ZERO)
	container.add_child(panel)
	return panel

func _receiver(panel: Window, script: Script, offset: Vector2) -> Control:
	var target: Control = script.new()
	ids.append(target.get_instance_id())
	target.position = offset
	target.size = Vector2(100, 100)
	panel.add_child(target)
	return target

func _backdrop(panel: Window) -> void:
	var background := ColorRect.new()
	background.size = Vector2(160, 160)
	background.color = Color.RED
	background.mouse_filter = Control.MOUSE_FILTER_IGNORE
	panel.add_child(background)
	panel.move_child(background, 0)

func _paint(parent: Control, color: Color) -> void:
	var ink := ColorRect.new()
	ink.color = color
	ink.mouse_filter = Control.MOUSE_FILTER_IGNORE
	ink.size = parent.size
	parent.add_child(ink)

# Independent expected footprint in the receiving window, before pointer release.
static func matches_frame(image: Image, mode: String) -> bool:
	if image == null or image.get_size() != Vector2i(160, 160):
		return false
	var rect := Rect2i(20, 20, 100, 100)
	match mode:
		"overlay", "retarget":
			pass
		"clip", "restore":
			rect.size.x = 30
		"mirror_out", "mirror_restore":
			rect = Rect2i(0, 20, 20, 100)
		"shift":
			rect.position = Vector2i(30, 40)
		"shift_out":
			rect = Rect2i(100, 20, 60, 100)
		"third", "late_third":
			rect.position = Vector2i(15, 25)
		"mirror", "mirror_restore_ready", "normal", "reject", "ignore", "reenable", "restore_ready", "reenable_ready", "resize_restore", "move_restore", "roundtrip", "late_return":
			pass
		_:
			return false
	for y in 160:
		for x in 160:
			var pixel := image.get_pixel(x, y)
			if pixel.a < 0.99 or pixel.b > 0.1:
				return false
			if mode in ["overlay", "retarget"] and x >= 60 and y >= 30 and y < 130:
				if pixel.r < 0.9 or pixel.g < 0.9:
					return false
			elif rect.has_point(Vector2i(x, y)):
				if pixel.g < 0.9 or pixel.r > 0.1:
					return false
			elif pixel.r < 0.9 or pixel.g > 0.1:
				return false
	return true


func _capture(panel: Window, host: Control, target: Control, mode: String, sample := Vector2i(20, 20), overlay: Control = null) -> bool:
	var image: Image
	if native:
		await RenderingServer.frame_post_draw
		image = panel.get_texture().get_image()
	else:
		image = load("res://mask.gd").new().render(root, host, target, overlay)
	if not matches_frame(image, mode):
		push_error("Receiver frame mismatch: " + mode)
		return false
	if image.save_png(OS.get_environment("WINDOW_DROP_LOGS").path_join(mode + ".png")) != OK:
		return false
	if not native:
		image.set_pixelv(sample, Color.BLUE)
		var refused := not matches_frame(image, mode)
		print("MASK_CHECK ", mode, " damaged_refused=", refused)
		return refused
	return true

func _run() -> void:
	native = DisplayServer.get_name() != "headless"
	if native and (OS.get_environment("GODOT_KOTLIN_PASSIVE_WINDOW") != "1" or OS.get_environment("GODOT_KOTLIN_PASSIVE_POINTER") != "1"):
		quit(1)
		return
	if not native and "--source-exit" in OS.get_cmdline_user_args():
		for mode in ["hide", "detach", "queue", "free"]:
			await _source_exit(load("res://scripts/control_virtuals.kt"), mode, false)
			await _source_exit(load("res://scripts/control_virtuals.kt"), mode, true)
		var cleaned := ids.all(func(id): return not is_instance_id_valid(id))
		print("SOURCE_CLEAN released=", cleaned)
		quit(0 if cleaned else 1)
		return
	container = root
	if not native:
		var view := SubViewport.new()
		view.size = Vector2i(620, 260)
		root.add_child(view)
		view.notify_mouse_entered()
		container = view
	container.gui_embed_subwindows = not native
	var script := load("res://scripts/control_virtuals.kt")
	var transitions := ["hide_window", "move_window", "overlay", "retarget"]
	var modes := ["normal", "clip", "restore", "reject", "shift", "shift_out", "ignore", "reenable"]
	if native or "--mirror" in OS.get_cmdline_user_args():
		modes.append_array(["mirror", "mirror_out", "mirror_restore"])
	var gpu := not native and "--gpu-mask" in OS.get_cmdline_user_args()
	var routes := ["resize_restore", "move_restore", "third", "roundtrip", "late_third", "late_return"]
	transitions.append_array(routes)
	if not native and not gpu:
		transitions.append("focus_cancel")
	modes.append_array(transitions)
	for mode in modes:
		var first := _panel(Vector2i(10, 30))
		var second := _panel(Vector2i(240, 30))
		var src: Control = script.new()
		var dst: Control = script.new()
		var host := Control.new()
		ids.append(src.get_instance_id())
		ids.append(dst.get_instance_id())
		src.size = Vector2(100, 100)
		host.size = Vector2(50, 130)
		dst.size = Vector2(100, 100)
		dst.position = Vector2(20, 20)
		first.add_child(src)
		second.add_child(host)
		host.add_child(dst)
		_backdrop(second)
		var other: Control
		var third: Window
		if mode in ["third", "roundtrip"]:
			third = _panel(Vector2i(440, 30))
			other = _receiver(third, script, Vector2(15, 25))
			_backdrop(third)
			_paint(other, Color.GREEN)
		_paint(dst, Color.GREEN)
		await process_frame
		await process_frame
		var valid := first.is_embedded() != native and second.is_embedded() != native
		valid = valid and first.position.x + first.size.x < second.position.x
		if native:
			valid = valid and first.get_window_id() != second.get_window_id() and not first.has_focus() and not second.has_focus()
		_send(first, first, Vector2(20, 30), "hover")
		_send(first, first, Vector2(20, 30), "press")
		_send(first, second, Vector2(90, 60), "drag")
		valid = valid and first.gui_is_dragging() and second.gui_get_hovered_control() == dst
		host.clip_contents = mode in ["clip", "restore"]
		if mode in ["ignore", "reenable"]:
			dst.mouse_filter = Control.MOUSE_FILTER_IGNORE
		if mode == "shift":
			host.position = Vector2(10, 20)
		if mode == "shift_out":
			host.position = Vector2(80, 0)
		if mode.begins_with("mirror"):
			if mode == "mirror":
				dst.pivot_offset = Vector2(50, 50)
			dst.scale = Vector2(-1, 1)
		if mode == "reject":
			dst.call("kotlin_refuse_drops")
		await process_frame
		await process_frame
		var expect_stuck: bool = mode == "focus_cancel" and "--expect-stale" in OS.get_cmdline_user_args()
		var transition: bool = mode in transitions
		if (native or gpu) and not transition:
			var captured: bool = await _capture(second, host, dst, mode)
			valid = valid and captured
		if mode.begins_with("mirror"):
			var hit := dst.get_global_transform().affine_inverse() * Vector2(90, 60)
			valid = valid and hit.is_equal_approx(Vector2(30 if mode == "mirror" else -70, 40))
			if mode == "mirror_restore":
				dst.pivot_offset = Vector2(50, 50)
				var restored := dst.get_global_transform().affine_inverse() * Vector2(90, 60)
				valid = valid and restored.is_equal_approx(Vector2(30, 40))
		if mode == "restore":
			host.clip_contents = false
		if mode == "reenable":
			dst.mouse_filter = Control.MOUSE_FILTER_STOP
		# Keep the pointer in screen space even if the receiving window moves.
		var screen := second.position + Vector2i(90, 60)
		if (native or gpu) and mode in ["restore", "reenable", "mirror_restore"]:
			# No synthetic motion between restoring eligibility and releasing capture.
			await process_frame
			await process_frame
			var ready: String = mode + "_ready"
			var point := screen - second.position
			var local := Vector2i(dst.get_global_transform().affine_inverse() * Vector2(point))
			var frame_ok: bool = await _capture(second, host, dst, ready, point)
			var eligible := not host.clip_contents and dst.mouse_filter == Control.MOUSE_FILTER_STOP
			valid = valid and eligible and frame_ok and first.gui_is_dragging() and dst.get_viewport() == second
			valid = valid and point == Vector2i(90, 60) and local == Vector2i(30 if mode == "mirror_restore" else 70, 40)
			print("ROUTE_FRAME ", ready, " point=", point, " local=", local, " matched=", frame_ok)
		if transition:
			if mode == "hide_window":
				second.hide()
			elif mode == "resize_restore":
				second.size = Vector2i(64, 160)
			elif mode in ["move_window", "move_restore"]:
				second.position += Vector2i(110, 0)
			elif mode in ["late_third", "late_return", "focus_cancel"]:
				third = _panel(Vector2i(440, 30), mode != "focus_cancel")
				other = _receiver(third, script, Vector2(15, 25))
				_backdrop(third)
				_paint(other, Color.GREEN)
			elif third == null:
				other = _receiver(second, script, Vector2(60, 30))
				_paint(other, Color.YELLOW)
			await process_frame
			await process_frame
			if mode == "hide_window":
				valid = valid and not second.visible
			elif mode == "move_window":
				print("MOVED window=", second.position, " screen=", screen, " local=", screen - second.position)
				valid = valid and second.position.x == screen.x + 20
			elif mode in ["resize_restore", "move_restore"]:
				valid = valid and not Rect2i(second.position, second.size).has_point(screen)
				second.size = Vector2i(160, 160)
				second.position = screen - Vector2i(90, 60)
				await process_frame
				await process_frame
				valid = valid and second.size == Vector2i(160, 160) and screen - second.position == Vector2i(90, 60)
			elif mode == "focus_cancel":
				print("FOCUS_CANCEL focused=", third.has_focus(), " dragging=", first.gui_is_dragging())
				valid = valid and third.has_focus() and first.gui_is_dragging() == expect_stuck
			elif third != null:
				valid = valid and third.is_embedded() != native and third.position.x >= second.position.x + second.size.x
				if native:
					valid = valid and not third.has_focus() and third.get_window_id() != second.get_window_id()
				screen = third.position + Vector2i(80, 55)
				_send(first, third, Vector2(80, 55), "drag")
				valid = valid and third.gui_get_hovered_control() == other and first.gui_is_dragging()
				if mode in ["roundtrip", "late_return"]:
					screen = second.position + Vector2i(75, 80)
					_send(first, second, Vector2(75, 80), "drag")
					valid = valid and second.gui_get_hovered_control() == dst
			elif mode == "overlay":
				valid = valid and other.is_visible_in_tree() and other.get_index() > host.get_index()
				valid = valid and other.get_global_rect().has_point(Vector2(screen - second.position))
			elif mode == "retarget":
				screen += Vector2i(5, 5)
				_send(first, second, Vector2(screen - second.position), "drag")
				valid = valid and second.gui_get_hovered_control() == other
			if native:
				valid = valid and not first.has_focus() and (not second.visible or not second.has_focus())
		if (native or gpu) and mode in ["overlay", "retarget"]:
			var point := screen - second.position
			var local := Vector2i(other.get_global_transform().affine_inverse() * Vector2(point))
			var frame_ok: bool = await _capture(second, host, dst, mode, point, other)
			valid = valid and frame_ok and first.gui_is_dragging() and other.get_index() > host.get_index()
			valid = valid and local == (Vector2i(30, 30) if mode == "overlay" else Vector2i(35, 35))
			print("OVERLAY_FRAME ", mode, " point=", point, " local=", local, " matched=", frame_ok)
		if mode in routes and (native or gpu):
			var outward: bool = mode in ["third", "late_third"]
			var receiving := third if outward else second
			var target := other if outward else dst
			var point := screen - receiving.position
			var local := Vector2i(target.get_global_transform().affine_inverse() * Vector2(point))
			var wanted := Vector2i(65, 30) if outward else Vector2i(70, 40)
			if mode in ["roundtrip", "late_return"]:
				wanted = Vector2i(55, 60)
			var frame_ok: bool = await _capture(receiving, target if outward else host, target, mode, point)
			valid = valid and frame_ok and local == wanted and target.get_viewport() == receiving
			print("ROUTE_FRAME ", mode, " point=", point, " local=", local, " matched=", frame_ok)
		# Capture belongs to the source even if the target lost its native handle.
		_send(first, first, Vector2(screen - first.position), "release")
		var displaced: bool = mode in ["mirror_out", "clip", "shift_out", "ignore", "hide_window", "move_window", "overlay"]
		var stale: bool = displaced and "--expect-stale" in OS.get_cmdline_user_args()
		var checks := 1 if (displaced and not stale) or mode in ["retarget", "third", "late_third", "focus_cancel"] else 2
		var data := "payload@20,30->70,40" if mode in ["normal", "restore", "reenable", "resize_restore", "move_restore"] or stale else ""
		if mode == "shift":
			data = "payload@20,30->60,20"
		if mode in ["mirror", "mirror_restore"]:
			data = "payload@20,30->30,40"
		if mode == "mirror_out" and stale:
			data = "payload@20,30->-70,40"
		if mode == "shift_out" and stale:
			data = "payload@20,30->-10,40"
		if mode in ["roundtrip", "late_return"]:
			checks = 3
			data = "payload@20,30->55,60"
		if other != null:
			var result := str(other.call("kotlin_drag_state"))
			var expected := "drag=0 checks=2 dropped=payload@20,30->35,35" if mode == "retarget" else "drag=0 checks=0 dropped="
			if mode in ["third", "late_third"]:
				expected = "drag=0 checks=2 dropped=payload@20,30->65,30"
			if mode in ["roundtrip", "late_return"]:
				expected = "drag=0 checks=1 dropped="
			print("ALTERNATE ", mode, " ", result)
			valid = valid and result == expected
		if mode == "focus_cancel":
			print("POST dragging=", first.gui_is_dragging(), " src=", src.call("kotlin_drag_state"))
			valid = valid and first.gui_is_dragging() == expect_stuck and not first.gui_is_drag_successful()
			if expect_stuck:
				first.gui_cancel_drag()
		var state := str(dst.call("kotlin_drag_state"))
		valid = valid and not first.gui_is_dragging() and src.call("kotlin_drag_state") == "drag=1 checks=0 dropped="
		valid = valid and state == "drag=0 checks=%d dropped=%s" % [checks, data]
		print("WINDOW_DROP ", mode, " valid=", valid, " ", state)
		passed = passed and valid
		first.free()
		second.free()
		if third != null:
			third.free()
		await process_frame
	if not native:
		container.free()
	var released := ids.all(func(id): return not is_instance_id_valid(id))
	print("WINDOW_DROP_RESULT passed=", passed, " released=", released)
	quit(0 if passed and released else 1)

# An abandoned drag must not prevent the next source from using the same section.
func _source_exit(script: Script, mode: String, forced: bool) -> void:
	var view := SubViewport.new()
	view.size = Vector2i(620, 260)
	root.add_child(view)
	view.notify_mouse_entered()
	view.gui_embed_subwindows = true
	container = view
	var source := _panel(Vector2i(10, 30), forced)
	var second := _panel(Vector2i(240, 30))
	var peer := _panel(Vector2i(440, 30), true)
	var src := _receiver(source, script, Vector2.ZERO)
	var dst := _receiver(second, script, Vector2(20, 20))
	await process_frame
	await process_frame
	_send(source, source, Vector2(20, 30), "hover")
	if forced:
		src.force_drag("payload@20,30", null)
	else:
		_send(source, source, Vector2(20, 30), "press")
	_send(source, second, Vector2(90, 60), "drag")
	var started := source.gui_is_dragging() and second.gui_get_hovered_control() == dst
	var first_state := str(src.call("kotlin_drag_state"))
	peer.free()
	var retained := view.gui_is_dragging()
	match mode:
		"hide":
			source.hide()
		"detach":
			view.remove_child(source)
		"queue":
			source.queue_free()
		"free":
			source.free()
	await process_frame
	await process_frame
	var stuck := view.gui_is_dragging()
	var next := _panel(Vector2i(10, 30))
	var replacement := _receiver(next, script, Vector2.ZERO)
	await process_frame
	_send(next, next, Vector2(20, 30), "hover")
	_send(next, next, Vector2(20, 30), "press")
	_send(next, second, Vector2(90, 60), "drag")
	_send(next, next, Vector2(320, 60), "release")
	print("SOURCE_EXIT ", mode, " forced=", forced, " started=", started, " retained=", retained, " first=", first_state, " stuck=", stuck,
		" next=", replacement.call("kotlin_drag_state"), " destination=", dst.call("kotlin_drag_state"),
		" remaining=", view.gui_is_dragging())
	if is_instance_valid(source):
		source.free()
	view.free()
	await process_frame
