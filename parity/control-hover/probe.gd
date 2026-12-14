extends SceneTree

const FIXTURE := "res://scripts/kotlin_control_tooltip.kt"
var target: Viewport
var rendered := false
var failures := 0
var expect_stale := false

func _initialize() -> void:
	_run.call_deferred()

func _check(ok: bool, message: String) -> void:
	if not ok:
		print("CONTROL_HOVER_FAILURE ", message)
		failures += 1

func _settle() -> void:
	await create_timer(0.16).timeout
	await process_frame

func _move(point: Vector2) -> void:
	var event := InputEventMouseMotion.new()
	event.position = point
	event.relative = Vector2(20, 20)
	if rendered:
		event.device = 512
		event.window_id = root.get_window_id()
		event.position = root.get_final_transform() * point
		event.global_position = event.position
		Input.parse_input_event(event)
		Input.flush_buffered_events()
	else:
		target.push_input(event, true)
	await _settle()

func _popup(control: Control) -> PopupPanel:
	for child in control.get_children(true):
		if child is PopupPanel and child.visible and not child.is_queued_for_deletion():
			return child
	return null

func _text(control: Control) -> String:
	var popup := _popup(control)
	var label := popup.get_child(0) as Label if popup else null
	return label.text if label else ""

func _capture(control: Control, tag: String, text: String) -> int:
	var popup := _popup(control)
	_check(popup != null and _text(control) == text, tag + " expected " + text + " got " + _text(control))
	if not popup:
		return 0
	if rendered:
		_check(not popup.is_embedded() and not popup.has_focus(), tag + " native")
		var image := popup.get_texture().get_image()
		if image == null or image.is_empty():
			_check(false, tag + " readback")
			return 0
		var path := OS.get_environment("GODOT_KOTLIN_SHOT_DIR").path_join(tag + ".png")
		_check(image.save_png(path) == OK, tag + " save")
		var hash := HashingContext.new()
		hash.start(HashingContext.HASH_SHA256)
		hash.update(image.get_data())
		print("CONTROL_HOVER_FRAME step=", tag, " captured=true sha256=", hash.finish().hex_encode())
	return popup.get_instance_id()

func _ownership() -> void:
	var parent := Control.new()
	parent.size = Vector2(260, 120)
	parent.tooltip_text = "Inventory"
	target.add_child(parent)
	var child := Control.new()
	child.set_script(load(FIXTURE))
	child.size = Vector2(160, 64)
	child.mouse_filter = Control.MOUSE_FILTER_PASS
	child.call("configure_tooltip", "empty")
	parent.add_child(child)
	await process_frame
	await _move(Vector2(48, 28))
	var at := target.get_mouse_position()
	var initial := _capture(parent, "inventory", "Inventory")
	parent.tooltip_text = "custom hint"
	await _settle()
	var inherited := _text(parent) == "custom hint"
	print("CONTROL_HOVER_PARENT updated=", inherited, " stale=", _text(parent) == "Inventory")
	_check(inherited != expect_stale, "inherited")
	if not expect_stale:
		var changed := _capture(parent, "parent", "custom hint")
		_check(not is_instance_id_valid(initial), "original retained")
		# Same resolved text, different owner and authored tooltip body.
		child.call("configure_tooltip", "custom")
		child.tooltip_text = "first"
		await _settle()
		var own := _capture(child, "child", "custom:custom hint")
		_check(not is_instance_id_valid(changed) and _popup(parent) == null, "stale parent")
		parent.tooltip_text = "Equipment"
		await _settle()
		_check(is_instance_id_valid(own) and _text(child) == "custom:custom hint", "unrelated ancestor")
		child.call("configure_tooltip", "empty")
		child.tooltip_text = ""
		await _settle()
		var fallback := _capture(parent, "fallback", "Equipment")
		_check(not is_instance_id_valid(own) and _popup(child) == null, "stale child")
		child.call("configure_tooltip", "hidden")
		child.tooltip_text = "hidden"
		await _settle()
		_check(not is_instance_id_valid(fallback) and _popup(parent) == null and _popup(child) == null, "hidden")
		_check(child.call("tooltip_calls") == 2, "duplicate custom callback")
	_check(at == target.get_mouse_position(), "pointer changed")
	await _move(Vector2(320, 150))
	var id := child.get_instance_id()
	parent.free()
	_check(not is_instance_id_valid(id), "child retained")

func _title() -> void:
	var fold := FoldableContainer.new()
	fold.title = "Abilities"
	fold.tooltip_text = "Skill points"
	fold.size = Vector2(280, 120)
	target.add_child(fold)
	await _settle()
	await _move(Vector2(80, 10))
	var at := target.get_mouse_position()
	var first := _capture(fold, "title", "Skill points")
	fold.title_position = FoldableContainer.POSITION_BOTTOM
	await _settle()
	var cleared := _popup(fold) == null and not is_instance_id_valid(first)
	print("CONTROL_HOVER_TITLE cleared=", cleared, " stale=", _text(fold) == "Skill points")
	_check(cleared != expect_stale and at == target.get_mouse_position(), "moving title")
	if not expect_stale:
		await _move(Vector2(80, fold.size.y - 10))
		at = target.get_mouse_position()
		_check(_text(fold) == "Skill points", "bottom")
		fold.size.y += 60
		await _settle()
		_check(_popup(fold) == null and at == target.get_mouse_position(), "resize")
	fold.free()

func _run() -> void:
	var args := OS.get_cmdline_user_args()
	expect_stale = "--expect-stale" in args
	rendered = "--require-opengl" in args or "--require-rendering-device" in args
	if rendered:
		if (expect_stale or DisplayServer.get_name() == "headless" or OS.get_environment("GODOT_KOTLIN_PASSIVE_POINTER") != "1"
			or ("--require-rendering-device" in args and RenderingServer.get_rendering_device() == null)
			or ("--require-opengl" in args and RenderingServer.get_current_rendering_method() != "gl_compatibility")):
			quit(1)
			return
		root.gui_embed_subwindows = false
		target = root
	else:
		var key := "gui/timers/tooltip_delay_sec"
		var previous: Variant = ProjectSettings.get_setting(key)
		ProjectSettings.set_setting(key, 0.02)
		var offscreen := SubViewport.new()
		ProjectSettings.set_setting(key, previous)
		offscreen.size = Vector2i(480, 260)
		offscreen.gui_embed_subwindows = true
		root.add_child(offscreen)
		offscreen.notify_mouse_entered()
		target = offscreen
	await _ownership()
	await _title()
	if not rendered:
		target.free()
	await process_frame
	print("CONTROL_HOVER_RESULT failures=", failures)
	quit(int(failures != 0))
