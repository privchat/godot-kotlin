extends SceneTree

const ACTOR := "res://scripts/cross_actor.kt"
const HEIR := "res://scripts/cross_heir.kt"
var actor := Node2D.new()
var target := Node2D.new()
var button := Button.new()
var display := ColorRect.new()
var clicks := 0
var answer := ""
var hits := 0


func _initialize() -> void:
	_run.call_deferred()


func _pressed() -> void:
	clicks += 1
	answer = str(actor.call("kotlin_find_target", "Heir"))
	var current := actor.get_node_or_null("Heir")
	hits = -2 if not current else -1
	if current and current.has_method("kotlin_hits"):
		hits = int(current.call("kotlin_hits"))
	# Render only observed gameplay state. Magenta flags an unexpected answer.
	display.color = Color.MAGENTA
	if answer == "missing":
		display.color = Color.RED if current else Color.BLACK
	elif hits == 2 and answer == "target attacks for 15":
		display.color = Color.YELLOW
	elif hits == 1:
		if answer == "target attacks for 15":
			display.color = Color.GREEN
		if answer == "target attacks for 24":
			display.color = Color.BLUE


func _click(at: Vector2) -> void:
	for down in [true, false]:
		var event := InputEventMouseButton.new()
		event.device = 512
		event.window_id = root.get_window_id()
		event.position = root.get_final_transform() * at
		event.global_position = event.position
		event.button_index = MOUSE_BUTTON_LEFT
		event.pressed = down
		Input.parse_input_event(event)
		Input.flush_buffered_events()


func _run() -> void:
	actor.set_script(load(ACTOR))
	target.set_script(load(HEIR))
	target.name = "Heir"
	actor.add_child(target)
	root.add_child(actor)
	button.position = Vector2(28, 28)
	button.size = Vector2(120, 64)
	button.text = "Attack"
	button.pressed.connect(_pressed)
	root.add_child(button)
	display.position = Vector2(200, 32)
	display.size = Vector2(160, 128)
	root.add_child(display)
	var window := DisplayServer.get_name() != "headless"
	await process_frame
	await process_frame
	if window:
		_click(Vector2(175, 60))
	var outside := clicks
	var ok := outside == 0
	var colors := [Color.GREEN, Color.YELLOW, Color.RED, Color.BLUE, Color.BLACK]
	var pixels := true
	var steps := ["derived", "repeat", "wrong", "rebound", "freed"]
	for i in range(steps.size()):
		match steps[i]:
			"wrong":
				target.set_script(load(ACTOR))
			"rebound":
				target.set_script(load(HEIR))
				ok = ok and target.call("kotlin_hits") == 0
				target.set("power", 24)
			"freed":
				target.free()
		if window:
			_click(button.get_global_rect().get_center())
		else:
			button.pressed.emit()
		await process_frame
		print("BORROW_UI step=", steps[i], " answer=", answer, " hits=", hits)
		ok = ok and clicks == i + 1 and display.color == colors[i]
		if window:
			await RenderingServer.frame_post_draw
			var image := root.get_texture().get_image()
			var area := Rect2i(display.position + Vector2.ONE * 8, display.size - Vector2.ONE * 16)
			for y in range(area.position.y, area.end.y):
				for x in range(area.position.x, area.end.x):
					if image.get_pixel(x, y).to_html(false) != colors[i].to_html(false):
						pixels = false
			var file := OS.get_environment("BORROW_UI_LOGS").path_join(steps[i] + ".png")
			ok = image.save_png(file) == OK and ok
	if window:
		print("BORROW_UI_INPUT clicks=", clicks, " outside=", outside, " pixels=", pixels)
	else:
		print("BORROW_UI_API signals=", clicks)
	button.free()
	display.free()
	actor.free()
	await process_frame
	var released := not is_instance_valid(actor) and not is_instance_valid(target) and not is_instance_valid(button) and not is_instance_valid(display)
	print("BORROW_UI_RESULT passed=", ok and pixels, " released=", released)
	quit(0 if ok and pixels and released else 1)
