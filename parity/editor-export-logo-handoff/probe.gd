@tool
extends EditorPlugin

const SCRIPT_PATH := "@SCRIPT@"
const PLATFORM_NAME := "Parity Export Logo"

var platform: EditorExportPlatformExtension


func _enter_tree() -> void:
	var fixture: Script = load(SCRIPT_PATH)
	if fixture != null and fixture.can_instantiate() and fixture.is_tool():
		platform = EditorExportPlatformExtension.new()
		platform.set_script(fixture)
		add_export_platform(platform)
	_check.call_deferred()


func _exit_tree() -> void:
	if platform != null:
		remove_export_platform(platform)
		platform = null


func _export_action() -> Array:
	for menu: PopupMenu in EditorInterface.get_base_control().find_children("*", "PopupMenu", true, false):
		var settings := false
		var export_id := -1
		for index in range(menu.item_count):
			var text := menu.get_item_text(index)
			if text.begins_with("Project Settings"):
				settings = true
			elif text == "Export..." or text == "Export…":
				export_id = menu.get_item_id(index)
		if settings and export_id >= 0:
			return [menu, export_id]
	return []


func _dialog() -> AcceptDialog:
	for dialog: AcceptDialog in EditorInterface.get_base_control().find_children("*", "AcceptDialog", true, false):
		if dialog.title == "Export":
			return dialog
	return null


func _rebuild(action: Array, dialog: AcceptDialog) -> Array[int]:
	dialog.hide()
	EditorInterface.get_editor_settings().set_project_metadata("dialog_bounds", "export", Rect2(0, 0, 900, 500))
	action[0].id_pressed.emit(action[1])
	await _frames(8)
	if not dialog.visible:
		return []
	for menu: MenuButton in dialog.find_children("*", "MenuButton", true, false):
		if menu.text != "Add...":
			continue
		var items := menu.get_popup()
		for index in range(items.item_count):
			if items.get_item_text(index) == PLATFORM_NAME:
				var logo := items.get_item_icon(index)
				return [index, logo.get_instance_id() if logo != null else 0]
	return []


func _frames(count: int) -> void:
	for index in range(count):
		await get_tree().process_frame


func _size_of(cell: Array[int]) -> Vector2i:
	if cell.size() != 2 or cell[1] == 0:
		return Vector2i.ZERO
	var logo := instance_from_id(cell[1]) as GradientTexture2D
	return Vector2i(logo.get_width(), logo.get_height()) if logo != null else Vector2i.ZERO


func _check() -> void:
	await _frames(20)
	var action := _export_action()
	var dialog := _dialog()
	if platform == null or action.is_empty() or dialog == null or DisplayServer.get_name() != "headless":
		print("EXPORT_PLATFORM_LOGO unavailable platform=", platform != null, " action=", not action.is_empty(),
			" dialog=", dialog != null)
		get_tree().quit(1)
		return
	platform.call(&"configure", 0)
	var first := await _rebuild(action, dialog)
	var first_ok := _size_of(first) == Vector2i(31, 11)
	platform.call(&"configure", 1)
	var second := await _rebuild(action, dialog)
	var second_ok := _size_of(second) == Vector2i(32, 12)
	var replaced := first_ok and not is_instance_id_valid(first[1])
	var retained: Texture2D = instance_from_id(second[1]) if second_ok else null
	platform.call(&"configure", 2)
	var rejected := await _rebuild(action, dialog)
	var stale_while_live := second_ok and retained != null and is_instance_id_valid(second[1])
	retained = null
	var rejected_ok := rejected.size() == 2 and rejected[1] == 0 and stale_while_live and not is_instance_id_valid(second[1])
	var scoped := _verify_kotlin_contract()
	platform.call(&"configure", 3)
	var recovered := await _rebuild(action, dialog)
	var recovered_ok := _size_of(recovered) == Vector2i(34, 14)
	remove_export_platform(platform)
	var cleanup_called: bool = platform.call(&"cleanup_called")
	platform = null
	var removed := (await _rebuild(action, dialog)).is_empty()
	dialog.hide()
	await _frames(8)
	var released := recovered_ok and not is_instance_id_valid(recovered[1])
	print("EXPORT_PLATFORM_LOGO first=", first_ok, " second=", second_ok, " replaced=", replaced,
		" rejected=", rejected_ok, " recovered=", recovered_ok, " removed=", removed, " released=", released,
		" cleanup=", cleanup_called)
	var passed := first_ok and second_ok and replaced and rejected_ok and scoped and recovered_ok and removed \
		and released and cleanup_called
	print("EXPORT_PLATFORM_LOGO_RESULT failures=", 0 if passed else 1)
	get_tree().quit(0 if passed else 1)


func _verify_kotlin_contract() -> bool:
	if not platform.has_method(&"outside_refused"):
		return true
	var unused: int = platform.call(&"unused_id")
	var canceled: int = platform.call(&"canceled_id")
	var passed: bool = unused != 0 and not is_instance_id_valid(unused) and canceled != 0 \
		and not is_instance_id_valid(canceled) and platform.call(&"outside_refused") \
		and platform.call(&"wrong_class_refused")
	print("EXPORT_LOGO_SCOPE unreturned_and_canceled_freed=", passed)
	return passed
