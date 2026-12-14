@tool
extends "res://addons/scalars/inherited.gd"

var original: GradientTexture2D
var peer: Node


func _frames() -> void:
	for frame in 6:
		await get_tree().process_frame


func _key(menu: PopupMenu, code: Key) -> void:
	for down in [true, false]:
		var event := InputEventKey.new()
		event.window_id = menu.get_window_id()
		event.keycode = code
		event.physical_keycode = code
		event.pressed = down
		Input.parse_input_event(event)
		Input.flush_buffered_events()
		await get_tree().process_frame


func _click(button: Button) -> void:
	var window := button.get_window()
	var at := button.get_global_transform_with_canvas() * (button.size / 2)
	await _click_window_point(window, window.get_final_transform() * at)


func _action(label: String, cancel := false, keep_gradient := false) -> void:
	var row := _row("icon")
	if DisplayServer.get_name() == "headless":
		if not cancel:
			var value: Resource = null
			if label != "Clear":
				value = original.duplicate(label.ends_with("(Recursive)") and not keep_gradient)
			row.emit_changed("icon", value)
		return
	inspector.ensure_control_visible(row)
	await _frames()
	var picker := row.find_children("*", "EditorResourcePicker", true, false)[0] as EditorResourcePicker
	_check(picker.base_type == "Texture2D", "typed picker")
	# A populated picker also has a toggle for expanding the resource.
	var edit: Button
	for child in picker.get_children():
		if child is Button and child.toggle_mode:
			edit = child
	if not edit:
		_check(false, "resource menu button")
		return
	await _click(edit)
	await _frames()
	var menu: PopupMenu
	for child in picker.get_children(true):
		if child is PopupMenu and child.visible:
			menu = child
	if menu == null or menu.is_embedded() or menu.has_focus():
		_check(false, "no passive native menu")
		return
	var index := -1
	for i in menu.item_count:
		if menu.get_item_text(i) == label:
			index = i
	if index < 0:
		_check(false, "missing action " + label)
		menu.hide()
		return
	for step in menu.item_count:
		if menu.get_focused_item() == index:
			break
		await _key(menu, KEY_DOWN)
	_check(menu.get_focused_item() == index, label)
	await _key(menu, KEY_ENTER)
	await _frames()
	print("UNIQUE menu=", label, " cancel=", cancel, " closed=", not menu.visible)
	_check(not menu.visible, "menu closed")
	if not label.ends_with("(Recursive)"):
		return
	for child in picker.get_children(true):
		if child is ConfirmationDialog and child.visible:
			_check(not child.is_embedded() and not child.has_focus(), "native recursive dialog")
			if keep_gradient:
				await _uncheck_gradient(child)
			RenderingServer.force_draw(false)
			var file := ("kotlin" if KOTLIN else "csharp") + ("-cancel.png" if cancel else "-confirm.png")
			_check(child.get_texture().get_image().save_png(OS.get_environment("SCALAR_OUTPUT").path_join(file)) == OK, file)
			await _click(child.get_cancel_button() if cancel else child.get_ok_button())
			_check(not child.visible, "dialog closed")
			return
	_check(false, "no recursive dialog")


func _observe(step: String, expected: GradientTexture2D, deep := false) -> void:
	await _frames()
	var value: GradientTexture2D = target.get("icon")
	var ok := is_same(value, expected) and is_same(peer.get("icon"), original)
	ok = ok and original.width == 32 and original.gradient.get_color(0) == Color.BLACK
	if value:
		ok = ok and (is_same(value.gradient, original.gradient) != deep)
	var field: String = target.call("kotlin_icon")
	ok = ok and field == ("none" if not value else str(expected.width) + "x16")
	print("SCALAR key=icon step=", step, " field=", field, " deep=", deep, " ok=", ok)
	_check(ok, step)


func _run() -> void:
	await _frames()
	EditorInterface.open_scene_from_path("res://derived.tscn")
	await _frames()
	target = EditorInterface.get_edited_scene_root()
	peer = target.get_node("Unit")
	inspector = EditorInterface.get_inspector()
	EditorInterface.edit_node(target)
	await _frames()
	var manager := get_undo_redo()
	var id := manager.get_object_history_id(target)
	var history := manager.get_history_undo_redo(id)
	manager.clear_history(id)
	original = peer.get("icon")
	await _observe("loaded", original)
	# Inspector merges consecutive edits of the same property for 800 ms.
	var row := _row("icon")
	var start := Time.get_ticks_msec()
	row.emit_changed("icon", original.duplicate(true))
	var fresh: GradientTexture2D = target.get("icon")
	_check(fresh != original and fresh.gradient != original.gradient, "first rapid edit")
	row.emit_changed("icon", null)
	_check(target.get("icon") == null and history.get_history_count() == 1, "merged clear")
	print("RAPID elapsed_ms=", Time.get_ticks_msec() - start, " actions=", history.get_history_count())
	_check(history.undo(), "undo rapid edits")
	await _observe("merged", original)
	manager.clear_history(id)
	await _action("Make Unique")
	await _frames()
	var shallow: GradientTexture2D = target.get("icon")
	_check(shallow != original, "unique texture")
	await _observe("shallow", shallow)
	_check(history.undo(), "undo duplicate")
	await _observe("undo", original)
	_check(history.redo(), "redo duplicate")
	await _observe("redo", shallow)
	await _action("Make Unique (Recursive)", true)
	await _observe("cancel", shallow)
	await _action("Make Unique (Recursive)")
	await _frames()
	var deep: GradientTexture2D = target.get("icon")
	_check(deep != shallow and deep != original, "deep texture")
	await _observe("recursive", deep, true)
	deep.width = 64
	deep.gradient.set_color(0, Color.RED)
	await _observe("edited", deep, true)
	await _pixels("edited")
	var before := history.get_history_count()
	var changed := Time.get_ticks_msec()
	while Time.get_ticks_msec() - changed < 900:
		await get_tree().process_frame
	await _action("Clear")
	print("DISTINCT elapsed_ms=", Time.get_ticks_msec() - changed, " actions_added=", history.get_history_count() - before)
	_check(history.get_history_count() == before + 1, "independent clear")
	await _observe("clear", null)
	_check(history.undo(), "undo clear")
	await _observe("restored", deep, true)
	await _pixels("restored")
	manager.clear_history(id)
	await _observe("saved", deep, true)
	EditorInterface.save_scene_as("res://derived.tscn", DisplayServer.get_name() != "headless")
	await _frames()
	print("SCALAR_RESULT failures=", failures)
	get_tree().quit(0 if failures == 0 else 1)


func _pixels(step: String, shared := Color.BLACK, unique := Color.RED) -> void:
	if DisplayServer.get_name() == "headless":
		return
	var view := SubViewport.new()
	view.size = Vector2i(128, 16)
	view.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	add_child(view)
	for actor in [target, peer]:
		var rect := TextureRect.new()
		rect.texture = actor.get("icon")
		rect.size = Vector2(64, 16)
		rect.position.x = 0 if actor == target else 64
		rect.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
		view.add_child(rect)
	await _frames()
	RenderingServer.force_draw(false)
	var image := view.get_texture().get_image()
	var file := ("kotlin" if KOTLIN else "csharp") + "-" + step + ".png"
	_check(image.save_png(OS.get_environment("SCALAR_OUTPUT").path_join(file)) == OK, file)
	print("GPU step=", step, " unique=", image.get_pixel(0, 0), " shared=", image.get_pixel(64, 0))
	_check(image.get_pixel(0, 0).is_equal_approx(unique), "edited texture")
	_check(image.get_pixel(64, 0).is_equal_approx(shared), "peer texture")
	view.queue_free()
	await _frames()


func _uncheck_gradient(dialog: ConfirmationDialog) -> void:
	var tree := dialog.find_children("*", "Tree", true, false)[0] as Tree
	var root_item := tree.get_root()
	var ramp := root_item.get_first_child()
	if not ramp or ramp.get_text(1) != "gradient" or not ramp.is_checked(0):
		_check(false, "missing selected gradient")
		return
	var area := tree.get_item_area_rect(ramp, 0)
	var at := Vector2(area.position.x + tree.get_theme_icon("checked").get_width() / 2.0, area.get_center().y)
	await _click_window_point(dialog, dialog.get_final_transform() * (tree.get_global_transform_with_canvas() * at))
	print("SELECTIVE root=", root_item.is_checked(0), " gradient=", ramp.is_checked(0), " focused=", dialog.has_focus())
	_check(root_item.is_checked(0) and not ramp.is_checked(0) and not dialog.has_focus(), "deselect gradient")
