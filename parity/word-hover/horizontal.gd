extends SceneTree

# Extra headless check for the horizontal scrollbar path and queued updates.
var surface: SubViewport
var failures := 0

func _initialize() -> void:
	_run.call_deferred()

func _hint(word: String) -> String:
	return "Inspect " + word

func _settle() -> void:
	await create_timer(0.15).timeout
	await process_frame

func _check(edit: TextEdit, word: String, at: Vector2) -> void:
	var hints := PackedStringArray()
	for node in edit.get_children(true):
		if node is PopupPanel and node.visible and not node.is_queued_for_deletion():
			hints.append(node.get_child(0).text)
	var valid := hints == PackedStringArray([_hint(word)]) and surface.get_mouse_position() == at
	print("HORIZONTAL_HINT expected=", word, " actual=", hints, " ok=", valid)
	failures += int(not valid)

func _run() -> void:
	ProjectSettings.set_setting("gui/timers/tooltip_delay_sec", 0.02)
	surface = SubViewport.new()
	surface.size = Vector2i(480, 260)
	surface.gui_embed_subwindows = true
	root.add_child(surface)
	surface.notify_mouse_entered()
	for edit: TextEdit in [TextEdit.new(), CodeEdit.new()]:
		edit.size = Vector2(310, 100)
		edit.text = "Inventory Equipment " + "Scroll ".repeat(24)
		edit.set_tooltip_request_func(_hint)
		surface.add_child(edit)
		await _settle()
		var event := InputEventMouseMotion.new()
		event.position = Vector2(edit.get_pos_at_line_column(0, 3)) - Vector2(0, 6)
		event.relative = Vector2(20, 20)
		surface.push_input(event, true)
		await _settle()
		var at := surface.get_mouse_position()
		_check(edit, "Inventory", at)
		var dx := edit.get_pos_at_line_column(0, 13).x - edit.get_pos_at_line_column(0, 3).x
		edit.scroll_horizontal = dx
		await _settle()
		_check(edit, "Equipment", at)
		edit.scroll_horizontal = 0
		edit.scroll_horizontal = dx
		edit.scroll_horizontal = 0
		await _settle()
		_check(edit, "Inventory", at)
		edit.scroll_horizontal = dx
		edit.free()
		await _settle()
	surface.free()
	await process_frame
	print("HORIZONTAL_RESULT failures=", failures)
	quit(int(failures != 0))
