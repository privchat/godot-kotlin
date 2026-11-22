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
	viewport.push_input(event, true)

func _hover(viewport: Viewport) -> void:
	_push_motion(viewport, INSIDE)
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

func _run_cycle(viewport: SubViewport, owner: Control, prior_id: int) -> Dictionary:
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

func _probe() -> void:
	var script := load(SCRIPT) as Script
	if script == null or not script.can_instantiate():
		print("GAME_CONTROL_TOOLTIP_RESULT failures=1 mount=false")
		quit(1)
		return
	get_root().gui_embed_subwindows = true
	var setting := "gui/timers/tooltip_delay_sec"
	var original_delay: Variant = ProjectSettings.get_setting(setting)
	ProjectSettings.set_setting(setting, 0.02)
	var viewport := SubViewport.new()
	ProjectSettings.set_setting(setting, original_delay)
	viewport.size = Vector2i(320, 180)
	viewport.gui_embed_subwindows = true
	get_root().add_child(viewport)
	var owner := Control.new()
	owner.set_script(script)
	owner.position = Vector2(10, 10)
	owner.size = Vector2(100, 60)
	viewport.add_child(owner)
	var owner_id := owner.get_instance_id()

	# Exercise the genuine Viewport scheduling path without OS window events or pointer movement.
	viewport.notify_mouse_entered()
	await process_frame
	_push_motion(viewport, INSIDE)
	viewport.notify_mouse_exited()
	await create_timer(0.10).timeout
	var cancelled: bool = _panel(owner) == null and owner.call("tooltip_calls") == 0
	viewport.notify_mouse_entered()

	var first := await _run_cycle(viewport, owner, 0)
	var second := await _run_cycle(viewport, owner, first.custom_id)
	var authored: bool = first.authored and second.authored
	var fallback: bool = first.fallback and second.fallback
	var refused: bool = first.hidden and second.hidden and first.empty and second.empty
	var disposed: bool = first.disposed and second.disposed
	var callbacks: bool = owner.call("tooltip_calls") == 8
	viewport.free()
	var released := disposed and not is_instance_id_valid(owner_id)
	var passed := authored and fallback and refused and cancelled and callbacks and released
	print("GAME_CONTROL_TOOLTIP_WORKFLOW authored=", authored, " fallback=", fallback, " refused=", refused,
		" cancelled=", cancelled, " callbacks=", callbacks, " released=", released)
	print("GAME_CONTROL_TOOLTIP_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
