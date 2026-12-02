@tool
extends EditorPlugin

const SCRIPT_PATH := "@SCRIPT@"
const LABEL_PREFIX := "Parity Local Preview "
const TOOLTIP_PREFIX := "Preview available on local device "
const WRAP := 4294967296

var platform: EditorExportPlatformExtension


func _enter_tree() -> void:
	var script := load(SCRIPT_PATH) as Script
	if script != null and script.can_instantiate() and script.is_tool():
		platform = EditorExportPlatformExtension.new()
		platform.set_script(script)
		add_export_platform(platform)
	_verify.call_deferred()


func _exit_tree() -> void:
	_unregister()


func _unregister() -> bool:
	if platform == null:
		return true
	remove_export_platform(platform)
	var cleaned: bool = platform.call("_get_logo") == null
	platform = null
	return cleaned


func _devices() -> Array[String]:
	var devices: Array[String] = []
	for button in get_tree().root.find_children("*", "MenuButton", true, false):
		if button.tooltip_text != "Remote Deploy":
			continue
		var popup: PopupMenu = button.get_popup()
		for index in range(popup.item_count):
			var label := popup.get_item_text(index)
			if label.begins_with(LABEL_PREFIX):
				devices.append(label.trim_prefix(LABEL_PREFIX) + ":" + popup.get_item_tooltip(index).trim_prefix(TOOLTIP_PREFIX))
	return devices


func _configure(label: String, count: int, expected: Array[String]) -> bool:
	platform.call("kotlin_configure_deploy_options", count)
	for frame in range(45):
		await get_tree().process_frame
	var devices := _devices()
	var passed := devices == expected
	print("EXPORT_DEVICE_OPTIONS ", label, " entries=", ",".join(devices), " passed=", passed)
	return passed


func _verify() -> void:
	if platform == null:
		print("EXPORT_DEVICE_OPTIONS_RESULT unavailable")
		get_tree().quit(1)
		return

	var valid := await _configure("initial", 2, ["1:1", "2:2"])
	valid = await _configure("empty", 0, []) and valid
	if SCRIPT_PATH.get_extension() == "kt":
		valid = await _configure("positive", WRAP + 2, []) and valid
		valid = await _configure("negative", -WRAP + 2, []) and valid
	valid = await _configure("recovered", 1, ["1:1"]) and valid
	valid = await _configure("retired", 0, []) and valid
	var cleaned := _unregister()
	for frame in range(45):
		await get_tree().process_frame
	var cleared := _devices().is_empty()
	print("EXPORT_DEVICE_OPTIONS cleanup released_logo=", cleaned, " cleared=", cleared)
	valid = valid and cleaned and cleared
	print("EXPORT_DEVICE_OPTIONS_RESULT failures=", 0 if valid else 1)
	get_tree().quit(0 if valid else 1)
