extends SceneTree

const SCRIPT := "res://scripts/kotlin_control_tooltip.kt"
const INSIDE := Vector2(20, 20)
const OUTSIDE := Vector2(310, 170)

func _initialize() -> void:
	_probe.call_deferred()

func _push_motion(viewport: Viewport, point: Vector2) -> void:
	var event := InputEventMouseMotion.new()
	event.position = point
	event.global_position = point
	event.relative = Vector2(20, 20)
	if viewport is Window:
		event.device = 512
		event.window_id = viewport.get_window_id()
		event.position = viewport.get_final_transform() * point
		event.global_position = event.position
		Input.parse_input_event(event)
		Input.flush_buffered_events()
	else:
		viewport.push_input(event, true)

func _hover(viewport: Viewport, point: Vector2 = INSIDE) -> void:
	_push_motion(viewport, point)
	await create_timer(0.10).timeout

func _leave(viewport: Viewport) -> void:
	_push_motion(viewport, OUTSIDE)
	await process_frame
	await process_frame

func _panel(owner: Control) -> PopupPanel:
	for child in owner.get_children():
		if child is PopupPanel:
			return child
	return null

func _run_cycle(viewport: Viewport, owner: Control, prior_id: int) -> Dictionary:
	owner.call("configure_tooltip", "custom")
	await _hover(viewport)
	var custom_panel := _panel(owner)
	var custom_body := owner.find_child("AuthoredHint", true, false) as Label
	var custom_id: int = owner.call("tooltip_last_body")
	var authored := (custom_panel != null and custom_body != null and custom_body.get_parent() == custom_panel
		and custom_body.text == "custom:custom hint" and custom_body.get_instance_id() == custom_id
		and custom_id != prior_id)
	await _leave(viewport)
	var disposed := _panel(owner) == null and custom_id != 0 and not is_instance_id_valid(custom_id)

	owner.call("configure_tooltip", "default")
	await _hover(viewport)
	var stock_panel := _panel(owner)
	var stock_label := stock_panel.get_child(0) as Label if stock_panel != null else null
	var stock_id := stock_label.get_instance_id() if stock_label != null else 0
	var fallback: bool = stock_label != null and stock_label.text == "default hint" and owner.call("tooltip_last_body") == 0
	await _leave(viewport)
	disposed = disposed and _panel(owner) == null and stock_id != 0 and not is_instance_id_valid(stock_id)

	owner.call("configure_tooltip", "hidden")
	await _hover(viewport)
	var hidden_id: int = owner.call("tooltip_last_body")
	var hidden := _panel(owner) == null and hidden_id != 0 and hidden_id != custom_id and not is_instance_id_valid(hidden_id)
	await _leave(viewport)
	owner.call("configure_tooltip", "empty")
	await _hover(viewport)
	var empty: bool = _panel(owner) == null and owner.call("tooltip_last_body") == 0
	await _leave(viewport)
	return {"authored": authored, "fallback": fallback, "hidden": hidden, "empty": empty,
		"disposed": disposed, "custom_id": custom_id}

func _check_translation(viewport: Viewport, owner: Control, rendered: bool) -> bool:
	var previous_locale := TranslationServer.get_locale()
	var messages := Translation.new()
	messages.locale = "fr"
	messages.add_message("default hint", "Conseil de traduction")
	TranslationServer.add_translation(messages)
	TranslationServer.set_locale("fr")

	var point_verified := true
	var displayed := true
	var cancelled_and_custom: bool = owner.has_method("tooltip_translation_calls") \
		and owner.call("tooltip_translation_calls") == 2
	var disposed := true
	owner.tooltip_auto_translate_mode = Node.AUTO_TRANSLATE_MODE_DISABLED
	owner.call("configure_tooltip", "default")
	var placements := [
		[INSIDE, Node.AUTO_TRANSLATE_MODE_ALWAYS, "Conseil de traduction".length(), "translated", "fr"],
		[Vector2(80, 30), Node.AUTO_TRANSLATE_MODE_DISABLED, "default hint".length(), "untranslated", "fr"],
		[INSIDE, Node.AUTO_TRANSLATE_MODE_ALWAYS, "default hint".length(), "source", "en"],
		[INSIDE, Node.AUTO_TRANSLATE_MODE_ALWAYS, "Conseil de traduction".length(), "restored", "fr"],
	]
	var frame_digests := PackedStringArray()
	for placement: Array in placements:
		TranslationServer.set_locale(placement[4])
		var point: Vector2 = placement[0]
		await _hover(viewport, point)
		var panel := _panel(owner)
		var label := panel.get_child(0) as Label if panel else null
		var id := label.get_instance_id() if label else 0
		displayed = displayed and label != null and label.text == "default hint" \
			and label.auto_translate_mode == placement[1] and label.get_total_character_count() == placement[2]
		var expected := point - owner.position
		var actual: Vector2 = owner.call("tooltip_translation_point") if owner.has_method("tooltip_translation_point") else Vector2.INF
		var local_match := actual.is_equal_approx(expected)
		if rendered or not local_match:
			print("GAME_TOOLTIP_POSITION expected=(%.6f,%.6f) actual=(%.6f,%.6f)" % [expected.x, expected.y, actual.x, actual.y])
		point_verified = point_verified and local_match
		if rendered:
			var tag: String = placement[3]
			frame_digests.append(_save_frame(await _frame(viewport), tag))
		await _leave(viewport)
		disposed = disposed and _panel(owner) == null and id != 0 and not is_instance_id_valid(id)
	var counted: bool = cancelled_and_custom and owner.call("tooltip_translation_calls") == 2 + placements.size()
	var width_preserved := true
	if owner.has_method("tooltip_set_translation_mode"):
		var checks := [[Node.AUTO_TRANSLATE_MODE_ALWAYS, Node.AUTO_TRANSLATE_MODE_DISABLED, Node.AUTO_TRANSLATE_MODE_ALWAYS],
			[Node.AUTO_TRANSLATE_MODE_ALWAYS + 4294967296, Node.AUTO_TRANSLATE_MODE_DISABLED, Node.AUTO_TRANSLATE_MODE_DISABLED],
			[Node.AUTO_TRANSLATE_MODE_ALWAYS - 4294967296, Node.AUTO_TRANSLATE_MODE_DISABLED, Node.AUTO_TRANSLATE_MODE_DISABLED],
			[3, Node.AUTO_TRANSLATE_MODE_ALWAYS, Node.AUTO_TRANSLATE_MODE_ALWAYS],
			[Node.AUTO_TRANSLATE_MODE_DISABLED, Node.AUTO_TRANSLATE_MODE_ALWAYS, Node.AUTO_TRANSLATE_MODE_DISABLED]]
		var observed: Array[int] = []
		for check: Array in checks:
			owner.call("tooltip_set_translation_mode", check[0])
			owner.tooltip_auto_translate_mode = check[1]
			await _hover(viewport)
			var panel := _panel(owner)
			var label := panel.get_child(0) as Label if panel else null
			var id := label.get_instance_id() if label else 0
			observed.append(label.auto_translate_mode if label else -1)
			var character_count := "Conseil de traduction".length() if check[2] == Node.AUTO_TRANSLATE_MODE_ALWAYS else "default hint".length()
			width_preserved = (label != null and label.auto_translate_mode == check[2]
				and label.get_total_character_count() == character_count) and width_preserved
			await _leave(viewport)
			disposed = disposed and _panel(owner) == null and id != 0 and not is_instance_id_valid(id)
		print("TOOLTIP_TRANSLATION_ENUM observed=", observed, " preserved=", width_preserved)
	TranslationServer.remove_translation(messages)
	TranslationServer.set_locale(previous_locale)
	print("GAME_CONTROL_TOOLTIP_TRANSLATION displayed=", displayed, " local_point=", point_verified,
		" stock_only=", counted, " disposed=", disposed)
	var rendered_text := true
	if rendered:
		rendered_text = (frame_digests.size() == 4 and not frame_digests.has("")
			and frame_digests[0] == frame_digests[3] and frame_digests[0] != frame_digests[2] and not frame_digests[0].is_empty()
			and not frame_digests[1].is_empty() and frame_digests[0] != frame_digests[1])
		print("GAME_TOOLTIP_LANGUAGE source=", frame_digests[2], " restored=", frame_digests[3])
		print("GAME_TOOLTIP_GPU_LOCALIZED translated=", frame_digests[0], " untranslated=", frame_digests[1])
	return displayed and point_verified and counted and disposed and width_preserved and rendered_text

func _frame(viewport: Viewport) -> Image:
	await process_frame
	RenderingServer.force_draw(false)
	return viewport.get_texture().get_image()

func _save_frame(image: Image, tag: String) -> String:
	if image == null:
		return ""
	var shot_dir := OS.get_environment("GODOT_KOTLIN_SHOT_DIR")
	if not shot_dir.is_empty() and image.save_png(shot_dir.path_join(tag + ".png")) != OK:
		return ""
	var hashing := HashingContext.new()
	hashing.start(HashingContext.HASH_SHA256)
	hashing.update(image.get_data())
	return hashing.finish().hex_encode()

func _check_rendered_tooltip(viewport: Viewport, owner: Control) -> bool:
	var before := await _frame(viewport)
	owner.call("configure_tooltip", "custom")
	await _hover(viewport)
	var panel_present := _panel(owner) != null
	var during := await _frame(viewport)
	await _leave(viewport)
	var after := await _frame(viewport)
	var size_matches := (before != null and during != null and after != null
		and before.get_size() == during.get_size() and before.get_size() == after.get_size())
	var changed := size_matches and panel_present and before.get_data() != during.get_data()
	var restored := size_matches and _panel(owner) == null and before.get_data() == after.get_data()
	if changed:
		var digest := _save_frame(during, "tooltip")
		if digest.is_empty():
			return false
		print("GAME_TOOLTIP_GPU_FRAME changed=", changed, " restored=", restored,
			" size=", during.get_size(), " sha256=", digest)
	return changed and restored

func _probe() -> void:
	var script := load(SCRIPT) as Script
	if script == null or not script.can_instantiate():
		print("GAME_CONTROL_TOOLTIP_RESULT failures=1 mount=false")
		quit(1)
		return
	root.gui_embed_subwindows = true
	var metal := "--require-rendering-device" in OS.get_cmdline_user_args()
	var gl := "--require-opengl" in OS.get_cmdline_user_args()
	var rendered := metal or gl
	var viewport: Viewport = root
	var backdrop: ColorRect
	if rendered:
		if (DisplayServer.get_name() == "headless" or OS.get_environment("GODOT_KOTLIN_PASSIVE_POINTER") != "1"
			or (metal and RenderingServer.get_rendering_device() == null)
			or (gl and RenderingServer.get_current_rendering_method() != "gl_compatibility")):
			print("GAME_CONTROL_TOOLTIP_RESULT failures=1 passive_gpu=false")
			quit(1)
			return
		backdrop = ColorRect.new()
		backdrop.size = Vector2(320, 180)
		backdrop.color = Color("#263d52")
		backdrop.mouse_filter = Control.MOUSE_FILTER_IGNORE
		viewport.add_child(backdrop)
	else:
		var setting := "gui/timers/tooltip_delay_sec"
		var original_delay: Variant = ProjectSettings.get_setting(setting)
		ProjectSettings.set_setting(setting, 0.02)
		var offscreen := SubViewport.new()
		ProjectSettings.set_setting(setting, original_delay)
		offscreen.size = Vector2i(320, 180)
		offscreen.gui_embed_subwindows = true
		root.add_child(offscreen)
		viewport = offscreen
	var owner := Control.new()
	owner.set_script(script)
	owner.position = Vector2(10, 10)
	owner.size = Vector2(100, 60)
	viewport.add_child(owner)
	var owner_id := owner.get_instance_id()

	# Clear the hover before its timer expires, using process-local motion in the real window.
	if not rendered:
		viewport.notify_mouse_entered()
	await process_frame
	_push_motion(viewport, INSIDE)
	if rendered:
		_push_motion(viewport, OUTSIDE)
	else:
		viewport.notify_mouse_exited()
	await create_timer(0.10).timeout
	var cancelled: bool = _panel(owner) == null and owner.call("tooltip_calls") == 0
	if not rendered:
		viewport.notify_mouse_entered()

	var first := await _run_cycle(viewport, owner, 0)
	var second := await _run_cycle(viewport, owner, first.custom_id)
	var authored: bool = first.authored and second.authored
	var fallback: bool = first.fallback and second.fallback
	var refused: bool = first.hidden and second.hidden and first.empty and second.empty
	var disposed: bool = first.disposed and second.disposed
	var callbacks: bool = owner.call("tooltip_calls") == 8
	var translation := await _check_translation(viewport, owner, rendered)
	var gpu := true
	if rendered:
		gpu = await _check_rendered_tooltip(viewport, owner)
		owner.free()
		backdrop.free()
	else:
		viewport.free()
	var released := disposed and not is_instance_id_valid(owner_id)
	var passed := authored and fallback and refused and cancelled and callbacks and released and translation and gpu
	print("GAME_CONTROL_TOOLTIP_WORKFLOW authored=", authored, " fallback=", fallback, " refused=", refused,
		" cancelled=", cancelled, " callbacks=", callbacks, " released=", released)
	print("GAME_CONTROL_TOOLTIP_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
