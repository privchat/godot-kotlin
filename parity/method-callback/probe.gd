extends SceneTree

const STORE := "res://scripts/signal_ownership_store.kt"
var button := Button.new()
var status := ColorRect.new()
var gpu := false


func _initialize() -> void:
	_run.call_deferred()


func _host() -> Node:
	var host := Node.new()
	host.set_script(load(STORE))
	root.add_child(host)
	return host


func _click() -> void:
	if not gpu:
		button.pressed.emit()
		return
	for down in [true, false]:
		var event := InputEventMouseButton.new()
		event.device = 512
		event.window_id = root.get_window_id()
		event.position = root.get_final_transform() * button.get_global_rect().get_center()
		event.global_position = event.position
		event.button_index = MOUSE_BUTTON_LEFT
		event.pressed = down
		Input.parse_input_event(event)
		Input.flush_buffered_events()


func _frame(step: String, a: Node, b: Node, expected: Vector2i, color: Color) -> bool:
	_click()
	await process_frame
	var hits := Vector2i(a.call("kotlin_hits"), b.call("kotlin_hits"))
	print("METHOD_UI step=", step, " hits=", hits)
	if hits != expected:
		return false
	if not gpu:
		return true
	status.color = color
	await process_frame
	await RenderingServer.frame_post_draw
	var frame := root.get_texture().get_image()
	if frame == null or frame.is_empty():
		return false
	var file := OS.get_environment("METHOD_UI_LOGS").path_join(step + ".png")
	return frame.get_pixel(240, 80).to_html(false) == color.to_html(false) and frame.save_png(file) == OK


func _run() -> void:
	gpu = DisplayServer.get_name() != "headless"
	var a := _host()
	var b := _host()
	button.text = "Skill"
	button.position = Vector2(28, 28)
	button.size = Vector2(120, 64)
	root.add_child(button)
	status.position = Vector2(200, 32)
	status.size = Vector2(160, 128)
	root.add_child(status)
	await process_frame
	await process_frame
	var baseline := button.pressed.get_connections().size()
	var one: Callable = a.call("kotlin_click_callable")
	var two: Callable = b.call("kotlin_click_callable")
	var ok := one != two and one.get_argument_count() == 0 and button.pressed.connect(one) == OK
	for i in range(32):
		var again: Callable = a.call("kotlin_click_callable")
		if not button.pressed.is_connected(again):
			ok = false
	ok = await _frame("single", a, b, Vector2i(10, 0), Color.GREEN) and ok
	ok = button.pressed.connect(two) == OK and ok
	ok = await _frame("pair", a, b, Vector2i(20, 10), Color.YELLOW) and ok
	button.pressed.disconnect(a.call("kotlin_click_callable"))
	ok = await _frame("other", a, b, Vector2i(20, 20), Color.BLUE) and ok
	button.pressed.disconnect(b.call("kotlin_click_callable"))
	ok = await _frame("none", a, b, Vector2i(20, 20), Color.BLACK) and ok
	ok = button.pressed.get_connections().size() == baseline and ok
	ok = button.pressed.connect(a.call("kotlin_click_callable"), CONNECT_ONE_SHOT) == OK and ok
	ok = await _frame("once", a, b, Vector2i(30, 20), Color.RED) and ok
	_click()
	await process_frame
	ok = ok and a.call("kotlin_hits") == 30 and button.pressed.get_connections().size() == baseline
	button.free()
	status.free()
	a.free()
	b.free()
	await process_frame
	var released := not is_instance_valid(a) and not is_instance_valid(b) and not is_instance_valid(button) and not is_instance_valid(status)
	print("METHOD_UI_RESULT passed=", ok, " released=", released)
	quit(0 if ok and released else 1)
