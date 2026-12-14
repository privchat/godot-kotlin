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
		print("WORD_HOVER_FAILURE ", message)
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
		print("WORD_HOVER_FRAME step=", tag, " captured=true sha256=", hash.finish().hex_encode())
	return popup.get_instance_id()

var provider: Control

func _hint(word: String, prefix: String) -> String:
	provider.call("configure_tooltip", prefix + word)
	return provider.get_tooltip(Vector2.ZERO).strip_edges()

func _exercise() -> void:
	provider = Control.new()
	provider.set_script(load(FIXTURE))
	provider.size = Vector2(100, 50)
	var edit := CodeEdit.new()
	edit.size = Vector2(320, 100)
	edit.text = "Fireball\nFrostbolt\n" + "Mana\n".repeat(16)
	edit.set_tooltip_request_func(_hint.bind("Spell "))
	target.add_child(edit)
	await _settle()
	await _move(Vector2(edit.get_pos_at_line_column(0, 2)) - Vector2(0, 6))
	var at := target.get_mouse_position()
	var first := _capture(edit, "spell", "Spell Fireball hint")
	edit.set_line(0, "Blizzard")
	await _settle()
	var updated := _text(edit) == "Spell Blizzard hint" and not is_instance_id_valid(first)
	var stale := _text(edit) == "Spell Fireball hint"
	print("WORD_HOVER_EDIT updated=", updated, " stale=", stale)
	_check(stale if expect_stale else updated, "replace word")
	if not expect_stale:
		_capture(edit, "edited", "Spell Blizzard hint")
		edit.scroll_vertical = 1
		await _settle()
		_capture(edit, "scrolled", "Spell Frostbolt hint")
		edit.set_tooltip_request_func(_hint.bind("Skill "))
		await _settle()
		var prior := _capture(edit, "rebound", "Skill Frostbolt hint")
		edit.set_tooltip_request_func(Callable())
		await _settle()
		_check(_popup(edit) == null and not is_instance_id_valid(prior), "unbind")
		_check(at == target.get_mouse_position(), "pointer changed")
		edit.set_tooltip_request_func(_hint.bind("Use "))
		edit.text = "Potion"
		await _settle()
		_check(_popup(edit) == null, "no spontaneous popup")
		await _move(Vector2(edit.get_pos_at_line_column(0, 3)) - Vector2(0, 6))
		at = target.get_mouse_position()
		_check(_text(edit) == "Use Potion hint", "new word")
		edit.text = "Elixir"
		await _settle()
		var last := _capture(edit, "reset", "Use Elixir hint")
		edit.clear()
		await _settle()
		_check(at == target.get_mouse_position() and _popup(edit) == null and not is_instance_id_valid(last), "clear")
		edit.text = "Mana"
		await _settle()
		await _move(Vector2(edit.get_pos_at_line_column(0, 1)) - Vector2(0, 6))
		_check(_text(edit) == "Use Mana hint", "before teardown")
		edit.set_line(0, "Health")
	edit.free()
	provider.free()
	await _settle()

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
	await _exercise()
	if not rendered:
		target.free()
	await process_frame
	print("WORD_HOVER_RESULT failures=", failures)
	quit(int(failures != 0))
