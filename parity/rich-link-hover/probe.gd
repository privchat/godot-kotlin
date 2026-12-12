extends SceneTree

const FIXTURE := "res://scripts/kotlin_rich_link_hover.kt"
const AT := Vector2(20, 8)
const ENTERED := ["start:quest_a"]
const SWITCHED := ["start:quest_a", "end:quest_a", "start:quest_b"]
const CLEARED := ["start:quest_a", "end:quest_a", "start:quest_b", "end:quest_b"]
const REENTERED := ["start:quest_a", "end:quest_a"]


func _initialize() -> void:
	_run.call_deferred()


func _move(point: Vector2) -> void:
	var event := InputEventMouseMotion.new()
	event.device = 512
	event.window_id = root.get_window_id()
	event.position = root.get_final_transform() * point
	event.global_position = event.position
	event.relative = Vector2(4, 4)
	Input.parse_input_event(event)
	Input.flush_buffered_events()


func _panel(parent: Node) -> PopupPanel:
	for child in parent.get_children(true):
		if child is PopupPanel and child.visible and not child.is_queued_for_deletion():
			return child
		var nested := _panel(child)
		if nested:
			return nested
	return null


func _wait_tip(expected: String) -> bool:
	var deadline := Time.get_ticks_msec() + 1750
	while Time.get_ticks_msec() < deadline:
		var panel := _panel(root)
		var label := panel.get_child(0) as Label if panel and panel.get_child_count() else null
		if (label.text if label else "") == expected:
			return true
		await process_frame
	return false


func _snapshot(file: String) -> bool:
	await create_timer(0.15).timeout
	var panel := _panel(root)
	if not panel or panel.is_embedded() or panel.has_focus():
		return false
	var image := panel.get_texture().get_image()
	return image != null and not image.is_empty() and image.save_png(OS.get_environment("RICH_LINK_HOVER_LOGS").path_join(file)) == OK


func _label(fixture: Node, position: Vector2, clear_on_exit: bool) -> RichTextLabel:
	var label := RichTextLabel.new()
	label.threaded = true
	label.position = position
	label.size = Vector2(320, 72)
	root.add_child(label)
	for key in ["quest_a", "quest_b"]:
		fixture.call("add_link", label, key)
		label.newline()
	for i in range(12):
		label.add_text("Mission entry " + str(i))
		label.newline()
	fixture.call("watch_links", label, clear_on_exit)
	return label


func _scroll_to_second(label: RichTextLabel) -> bool:
	for y in range(int(AT.y) + 1, int(label.size.y)):
		if label.get_tooltip(Vector2(AT.x, y)) == "quest_b":
			label.get_v_scroll_bar().value = y - AT.y + 4
			return true
	return false


func _run() -> void:
	root.gui_embed_subwindows = false
	var script := load(FIXTURE) as Script
	var fixture := script.new() as Node if script and script.can_instantiate() else null
	if not fixture:
		quit(1)
		return
	root.add_child(fixture)
	var label := _label(fixture, Vector2(24, 24), false)
	await create_timer(0.4).timeout
	_move(label.position + AT)
	var first_tip := await _wait_tip("quest_a")
	var first_image := await _snapshot("quest-a.png")
	var entered := Array(fixture.call("events")) == ENTERED
	var pointer := root.get_mouse_position()
	var moved := _scroll_to_second(label)
	var second_tip := await _wait_tip("quest_b")
	var second_image := await _snapshot("quest-b.png")
	var switched := Array(fixture.call("events")) == SWITCHED
	var stationary := root.get_mouse_position() == pointer
	print("RICH_LINK_HOVER entered=", entered, " first_tip=", first_tip, " second_tip=", second_tip,
		" images=", first_image and second_image, " switched=", switched, " stationary=", stationary)
	label.clear()
	label.is_finished()
	await create_timer(0.35).timeout
	var trace_after_clear := Array(fixture.call("events"))
	var cleared := trace_after_clear == CLEARED
	var stale := trace_after_clear == ENTERED
	var dismissed := await _wait_tip("")
	print("RICH_LINK_HOVER_CLEAR ended=", cleared, " dismissed=", dismissed)
	var label_id := label.get_instance_id()
	label.free()
	fixture.free()

	var baseline := "--expect-stale" in OS.get_cmdline_user_args()
	var passed := moved and entered and first_tip and second_tip and first_image and second_image and stationary and dismissed
	passed = passed and (stale and not switched if baseline else switched and cleared)
	if not baseline:
		var callback_fixture := script.new() as Node
		root.add_child(callback_fixture)
		var callback_label := _label(callback_fixture, Vector2(24, 130), true)
		await create_timer(0.4).timeout
		_move(callback_label.position + AT)
		var kickoff := await _wait_tip("quest_a")
		var reentry_scroll := _scroll_to_second(callback_label)
		await create_timer(0.4).timeout
		var left := Array(callback_fixture.call("events")) == REENTERED
		var no_tip := await _wait_tip("")
		var empty := callback_label.get_parsed_text().is_empty()
		print("RICH_LINK_HOVER_CALLBACK first=", kickoff, " scroll=", reentry_scroll,
			" ended_once=", left, " content_cleared=", empty, " dismissed=", no_tip)
		passed = passed and kickoff and reentry_scroll and left and no_tip and empty
		callback_label.free()
		callback_fixture.free()

	await process_frame
	var released := not is_instance_id_valid(label_id) and _panel(root) == null
	print("RICH_LINK_HOVER_RESULT passed=", passed, " released=", released)
	quit(0 if passed and released else 1)
