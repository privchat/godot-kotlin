extends SceneTree

var target: Viewport
var tile: Control
var gpu := false
var bodies := []
var ok := true

func _initialize() -> void:
	_run.call_deferred()

func _move(at: Vector2) -> void:
	var event := InputEventMouseMotion.new()
	event.position = at
	event.relative = Vector2.ONE
	if gpu:
		event.device = 512
		event.window_id = root.get_window_id()
		event.position = root.get_final_transform() * at
		event.global_position = event.position
		Input.parse_input_event(event)
		Input.flush_buffered_events()
	else:
		target.push_input(event, true)
	await create_timer(0.22).timeout
	await process_frame

func _sample(step: String, point: Vector2, local: Vector2 = Vector2.ZERO) -> void:
	tile.call("configure_tooltip", step)
	await _move(point)
	var expected := local != Vector2.ZERO
	var hit := (target.gui_get_hovered_control() == tile) == expected
	var visible := []
	for child in tile.get_children(true):
		if child is PopupPanel and child.visible and not child.is_queued_for_deletion():
			visible.append(child)
	hit = hit and visible.size() == int(expected)
	if expected and hit:
		var popup: PopupPanel = visible[0]
		var label := popup.get_child(0) as Label
		var body: int = tile.call("tooltip_last_body")
		var count: int = tile.call("tooltip_translation_calls")
		print("DETAIL ", step, " text=", label.text)
		hit = label.get_instance_id() == body and not bodies.has(body) and label.text.strip_edges() == "custom:" + step + " hint"
		bodies.append(body)
		if gpu:
			var image := popup.get_texture().get_image()
			var path := OS.get_environment("CLIP_UI_LOGS").path_join(step + ".png")
			hit = hit and not popup.is_embedded() and not popup.has_focus() and image.save_png(path) == OK
		# Only the default Label path invokes the local translation callback.
		await _move(Vector2(300, 200))
		hit = hit and not is_instance_id_valid(body)
		tile.call("configure_tooltip", "default")
		await _move(point)
		var actual: Vector2 = tile.call("tooltip_translation_point")
		print("LOCAL ", step, " at=", actual)
		hit = hit and tile.call("tooltip_translation_calls") > count and actual.distance_to(local) < 0.001
	print("CLIP_UI ", step, " hit=", hit)
	ok = ok and hit

var drops: Array[String] = []
var replacement: Control

func _drag_case(host: Control, mode: String) -> void:
	var at := Vector2(175, 145)
	host.clip_contents = false
	tile.force_drag(mode, null)
	await _move(at)
	var ready := target.gui_is_dragging() and target.gui_get_hovered_control() == tile
	host.clip_contents = true
	replacement.visible = mode == "replacement"
	if mode != "same_frame":
		await process_frame
		await process_frame
	if mode == "restored":
		host.clip_contents = false
	var release := InputEventMouseButton.new()
	release.position = at
	release.global_position = at
	release.button_index = MOUSE_BUTTON_LEFT
	release.pressed = false
	target.push_input(release, true)
	await process_frame
	var delivered := drops.count(mode)
	var settled := not target.gui_is_dragging() and (target.gui_get_hovered_control() == tile) == (mode == "restored")
	settled = settled and (mode != "replacement" or target.gui_get_hovered_control() == replacement) and not drops.has("wrong")
	replacement.hide()
	print("CLIP_DRAG ", mode, " ready=", ready, " delivered=", delivered, " settled=", settled)
	ok = ok and ready and settled and delivered == int(mode == "restored")

func _run() -> void:
	gpu = DisplayServer.get_name() != "headless"
	if gpu:
		if OS.get_environment("GODOT_KOTLIN_PASSIVE_POINTER") != "1":
			quit(1)
			return
		root.gui_embed_subwindows = false
		target = root
	else:
		var view := SubViewport.new()
		view.size = Vector2i(480, 260)
		view.gui_embed_subwindows = true
		root.add_child(view)
		view.notify_mouse_entered()
		target = view
	var host := Control.new()
	host.position = Vector2(200, 30)
	host.size = Vector2(80, 60)
	host.rotation_degrees = 90
	host.clip_contents = true
	target.add_child(host)
	tile = load("res://scripts/kotlin_control_tooltip.kt").new()
	tile.position = Vector2(40, 10)
	tile.size = Vector2(100, 40)
	host.add_child(tile)
	await process_frame
	await _sample("inside", Vector2(180, 80), Vector2(10, 10))
	await _sample("outside", Vector2(180, 140))
	host.clip_contents = false
	await _sample("unclipped", Vector2(175, 145), Vector2(75, 15))
	if not gpu and OS.get_environment("CLIP_FIXED") == "1":
		tile.call("configure_tooltip", "stationary")
		await _move(Vector2(300, 200))
		await _move(Vector2(175, 145))
		var body: int = tile.call("tooltip_last_body")
		var acquired := is_instance_id_valid(body) and target.gui_get_hovered_control() == tile
		host.clip_contents = true
		await process_frame
		await process_frame
		var freed := not is_instance_id_valid(body)
		var exited := target.gui_get_hovered_control() != tile
		host.clip_contents = false
		await process_frame
		await process_frame
		var restored := target.gui_get_hovered_control() == tile
		host.clip_contents = true
		target.notify_mouse_exited()
		await process_frame
		await process_frame
		var left := target.gui_get_hovered_control() == null
		target.notify_mouse_entered()
		print("CLIP_FIXED acquired=", acquired, " freed=", freed, " exited=", exited, " restored=", restored, " left=", left)
		ok = ok and acquired and freed and exited and restored and left
	if not gpu and OS.get_environment("CLIP_DRAG") == "1":
		tile.set_drag_forwarding(Callable(), func(_at, _data): return true, func(_at, data): drops.append(data))
		replacement = Control.new()
		replacement.position = Vector2(155, 125)
		replacement.size = Vector2(40, 40)
		replacement.hide()
		target.add_child(replacement)
		target.move_child(replacement, 0)
		replacement.set_drag_forwarding(Callable(), func(_at, _data): return true, func(_at, _data): drops.append("wrong"))
		for mode in ["same_frame", "delayed", "replacement", "restored"]:
			await _drag_case(host, mode)
	host.hide()
	await _sample("hidden", Vector2(180, 140))
	host.show()
	host.clip_contents = true
	await _sample("restored", Vector2(170, 90), Vector2(20, 20))
	await _move(Vector2(300, 200))
	host.free()
	if not gpu:
		host = Control.new()
		target.add_child(host)
		host.clip_contents = true
		target.free()
	await process_frame
	var released := bodies.size() == 3 and bodies.all(func(id): return not is_instance_id_valid(id))
	print("CLIP_UI_RESULT passed=", ok, " released=", released)
	quit(0 if ok and released else 1)
