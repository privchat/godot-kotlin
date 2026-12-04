@tool
extends EditorPlugin

const PLATFORM_SCRIPT := "@SCRIPT@"
const DEVICE_LABEL := "Inert Preview Device"
const WRAP := 4294967296

var platform: EditorExportPlatformExtension

func _enter_tree() -> void:
	var fixture: Script = load(PLATFORM_SCRIPT)
	if fixture != null and fixture.can_instantiate() and fixture.is_tool():
		platform = EditorExportPlatformExtension.new()
		platform.set_script(fixture)
		add_export_platform(platform)
	_verify.call_deferred()

func _exit_tree() -> void:
	if platform != null:
		remove_export_platform(platform)
		platform = null

func _button() -> MenuButton:
	for item in get_tree().root.find_children("*", "MenuButton", true, false):
		if item.tooltip_text == "Remote Deploy":
			return item
	return null

func _device_index(popup: PopupMenu) -> int:
	for i in range(popup.item_count):
		if popup.get_item_text(i) == DEVICE_LABEL:
			return i
	return -1

func _result_box() -> RichTextLabel:
	for item in get_tree().root.find_children("*", "AcceptDialog", true, false):
		if item.title == "Project Run":
			for child in item.find_children("*", "RichTextLabel", true, false):
				return child
	return null

func _verify() -> void:
	if platform == null or DisplayServer.get_name() != "headless":
		print("LOCAL_DEVICE_RESULT unavailable")
		get_tree().quit(1)
		return
	var settings := EditorInterface.get_editor_settings()
	for key in ["run_deploy_remote_debug", "run_file_server", "run_debug_collisions", "run_debug_navigation"]:
		settings.set_project_metadata("debug_options", key, false)
	var button := _button()
	var result_box := _result_box()
	for frame in range(60):
		await get_tree().process_frame
	if button == null or result_box == null or _device_index(button.get_popup()) < 0:
		print("LOCAL_DEVICE_RESULT missing_menu")
		get_tree().quit(1)
		return
	var popup := button.get_popup()
	var popup_id := popup.get_item_id(_device_index(popup))
	var rows := [[OK, true], [ERR_INVALID_PARAMETER, false]]
	if PLATFORM_SCRIPT.get_extension() == "kt":
		rows.append_array([[WRAP, false], [-WRAP, false], [48, false], [-1, false]])
	rows.append([OK, true])
	var valid := true
	for i in range(rows.size()):
		var row: Array = rows[i]
		platform.call("configure", row[0], true)
		result_box.clear()
		popup.id_pressed.emit(popup_id)
		var text := result_box.get_parsed_text()
		var success := text.contains("Completed successfully.")
		var failed := text.contains("Failed.")
		var state: String = platform.call("state")
		print("LOCAL_DEVICE case=", i, " result=", row[0], " success=", success, " failed=", failed, " state=", state)
		valid = valid and success == row[1] and failed != row[1] and state == "%d:local_preview_fixture:0:0" % (i + 1)
	platform.call("configure", OK, false)
	for frame in range(45):
		await get_tree().process_frame
	var cleared := _device_index(popup) < 0
	remove_export_platform(platform)
	var released: bool = platform.call("_get_logo") == null
	platform = null
	print("LOCAL_DEVICE_CLEANUP removed=", cleared, " released=", released)
	valid = valid and cleared and released
	print("LOCAL_DEVICE_RESULT failures=", 0 if valid else 1)
	get_tree().quit(0 if valid else 1)
