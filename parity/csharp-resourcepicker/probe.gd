@tool
extends EditorPlugin

const SCRIPT := "@SCRIPT@"
# EditorResourcePicker::OBJ_MENU_CLEAR in the locked beta3. The label is translated.
const CLEAR_ID := 3

func _enter_tree() -> void:
	_run.call_deferred()

func _failure(message: String) -> void:
	print("CSHARP_RESOURCEPICKER_FAILURE ", message)
	get_tree().quit(1)

func _open(picker: EditorResourcePicker) -> PopupMenu:
	for node in picker.find_children("*", "Button", false, false):
		var button := node as Button
		if button.toggle_mode:
			button.button_pressed = true
			button.pressed.emit()
			for child in picker.find_children("*", "PopupMenu", false, false):
				return child as PopupMenu
	return null

func _item(menu: PopupMenu, label: String) -> int:
	if menu == null:
		return -1
	for i in range(menu.item_count):
		if menu.get_item_text(i) == label:
			return menu.get_item_id(i)
	return -1

func _run() -> void:
	var fs := EditorInterface.get_resource_filesystem()
	for _i in range(120):
		if not fs.is_scanning():
			break
		await get_tree().process_frame
	var fixture := load(SCRIPT) as Script
	if fixture == null:
		_failure("fixture")
		return
	for round in range(2):
		var picker := EditorResourcePicker.new()
		picker.base_type = "Gradient"
		picker.set_script(fixture)
		EditorInterface.get_base_control().add_child(picker)
		await get_tree().process_frame
		var menu := _open(picker)
		var custom := _item(menu, "Create Probe Gradient") == 800
		var replaced := _item(menu, "Gradient") == -1
		if not custom or not replaced:
			picker.free()
			_failure("custom option")
			return
		var before := str(picker.call("kotlin_picker_counts")) == "1:0"
		menu.id_pressed.emit(800)
		menu.hide()
		var made := picker.edited_resource
		var selected := made is Gradient and made.resource_name == "picker probe"
		var handled := str(picker.call("kotlin_picker_counts")) == "1:1"
		var weak: WeakRef = weakref(made)
		made = null
		menu = _open(picker)
		var has_clear := menu.get_item_index(CLEAR_ID) != -1
		if has_clear:
			menu.id_pressed.emit(CLEAR_ID)
		menu.hide()
		await get_tree().process_frame
		var cleared := has_clear and picker.edited_resource == null
		picker.set_script(null)
		menu = _open(picker)
		var restored := _item(menu, "Create Probe Gradient") == -1 and _item(menu, "Gradient") >= 100
		menu.hide()
		var picker_ref: WeakRef = weakref(picker)
		picker.free()
		var released := picker_ref.get_ref() == null
		await get_tree().process_frame
		print("PICKER_RESOURCE round=", round, " weak_released=", weak.get_ref() == null)
		print("CSHARP_RESOURCEPICKER round=", round, " custom=", custom, " replaced=", replaced, " before=", before,
			" selected=", selected, " handled=", handled, " cleared=", cleared, " restored=", restored, " released=", released)
		if not (custom and replaced and before and selected and handled and cleared and restored and released):
			_failure("round")
			return
	print("CSHARP_RESOURCEPICKER_RESULT failures=0")
	get_tree().quit(0)
