@tool
extends EditorPlugin

const SCRIPT_PATH := "@SCRIPT@"
const TITLE := "Build Gradient "
const CLEAR_ID := 3

func _enter_tree() -> void:
	check_actions.call_deferred()

func open_menu(picker: EditorResourcePicker) -> PopupMenu:
	for node in picker.find_children("*", "Button", false, false):
		var button := node as Button
		if button.toggle_mode:
			button.button_pressed = true
			button.pressed.emit()
			var menus := picker.find_children("*", "PopupMenu", false, false)
			return menus[0] as PopupMenu if not menus.is_empty() else null
	return null

func item_index(popup: PopupMenu, label: String) -> int:
	if popup == null:
		return -1
	for i in popup.item_count:
		if popup.get_item_text(i) == label:
			return i
	return -1

func current_id(picker: EditorResourcePicker) -> int:
	var current := picker.edited_resource
	return current.get_instance_id() if current != null else 0

func has_gradient(picker: EditorResourcePicker, label: String) -> bool:
	var current := picker.edited_resource as Gradient
	return current != null and current.resource_name == label

func persist_gradient(picker: EditorResourcePicker, round_: int) -> bool:
	var current := picker.edited_resource as Gradient
	var path := "res://actions/picker_%d.tres" % round_
	if current == null or ResourceSaver.save(current, path) != OK:
		return false
	var reloaded := ResourceLoader.load(path, "Gradient", ResourceLoader.CACHE_MODE_IGNORE) as Gradient
	return reloaded != null and reloaded.resource_name == "B"

func check_round(fixture: Script, round_: int) -> bool:
	var picker := EditorResourcePicker.new()
	picker.base_type = "Gradient"
	picker.set_script(fixture)
	EditorInterface.get_base_control().add_child(picker)
	await get_tree().process_frame
	var popup := open_menu(picker)
	var a := item_index(popup, TITLE + "A")
	if a < 0:
		picker.free()
		return false
	var old_id := popup.get_item_id(a)
	popup.hide()
	picker.call("configure_action", "B")
	popup = open_menu(picker)
	var b := item_index(popup, TITLE + "B")
	if b < 0:
		picker.free()
		return false
	var current_action := popup.get_item_id(b)
	var regenerated := current_action != old_id and item_index(popup, TITLE + "A") < 0

	# Replay a queued selection after the editor rebuilt the menu.
	popup.id_pressed.emit(old_id)
	var stale: bool = current_id(picker) == 0 and picker.call("action_count") == 0

	# A native menu accelerator drives the current selection through activate_item().
	popup.set_item_accelerator(b, KEY_G)
	var press := InputEventKey.new()
	press.keycode = KEY_G
	press.pressed = true
	var before: int = picker.call("action_count")
	var activated := popup.activate_item_by_event(press)
	var selected: bool = activated and has_gradient(picker, "B")
	selected = selected and picker.call("action_count") == before + 1
	var selected_id := current_id(picker)
	popup.id_pressed.emit(current_action)
	var once: bool = picker.call("action_count") == before + 1 and selected_id != 0 and current_id(picker) == selected_id
	var persisted := persist_gradient(picker, round_)

	picker.call("configure_action", "duplicate")
	popup.hide()
	popup = open_menu(picker)
	var rejected := item_index(popup, TITLE + "duplicate") < 0
	var retained := has_gradient(picker, "B")
	var resource_id := current_id(picker)
	var clear := popup.get_item_index(CLEAR_ID)
	if clear >= 0:
		popup.id_pressed.emit(CLEAR_ID)
	popup.hide()
	await get_tree().process_frame
	var cleared := clear >= 0 and picker.edited_resource == null and resource_id != 0

	picker.set_script(null)
	popup = open_menu(picker)
	var restored := item_index(popup, "Gradient") >= 0 and item_index(popup, TITLE + "duplicate") < 0
	if popup != null:
		popup.hide()
	var id := picker.get_instance_id()
	picker.free()
	for frame in 12:
		await get_tree().process_frame
	var released := not is_instance_id_valid(id)
	print("PICKER_ACTION_RESOURCE round=", round_, " still_native=", is_instance_id_valid(resource_id))
	print("CSHARP_EDITOR_PICKER_ACTIONS_ROUND round=", round_, " regenerated=", regenerated,
		" stale=", stale, " selected=", selected, " once=", once, " rejected=", rejected, " retained=", retained,
		" persisted=", persisted, " cleared=", cleared, " restored=", restored, " released=", released)
	return regenerated and stale and selected and once and rejected and retained and persisted and cleared and restored and released

func check_actions() -> void:
	for frame in 12:
		await get_tree().process_frame
	var fixture := load(SCRIPT_PATH) as Script
	var failures := 0
	for round_ in 2:
		if not await check_round(fixture, round_):
			failures += 1
	print("CSHARP_EDITOR_PICKER_ACTIONS_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)
