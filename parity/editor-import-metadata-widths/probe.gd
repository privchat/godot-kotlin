@tool
extends EditorPlugin

const IMPORTER_SCRIPT := "@SCRIPT@"
const ALPHA := "res://reference.widealpha"
const BETA := "res://reference.widebeta"
const WRAP := 4294967296
const ICON := "res://import-width-symbol.svg"

var alpha: EditorImportPlugin
var beta: EditorImportPlugin


func _enter_tree() -> void:
	var script := load(IMPORTER_SCRIPT) as Script
	if script != null and script.can_instantiate() and script.is_tool():
		alpha = EditorImportPlugin.new()
		alpha.set_script(script)
		alpha.call("kotlin_set_import_metadata", "widealpha", 0, 7)
		beta = EditorImportPlugin.new()
		beta.set_script(script)
		beta.call("kotlin_set_import_metadata", "widebeta", 0, 11)
		add_import_plugin(alpha)
		add_import_plugin(beta)
	_run.call_deferred()


func _exit_tree() -> void:
	_unregister()


func _unregister() -> void:
	if alpha != null:
		remove_import_plugin(alpha)
		alpha = null
	if beta != null:
		remove_import_plugin(beta)
		beta = null


func _manifest_version(path: String) -> int:
	var metadata := ConfigFile.new()
	return metadata.get_value("remap", "importer_version", 0) if metadata.load(path + ".import") == OK else -1


func _batch(filesystem: EditorFileSystem, label: String, order: int, version: int) -> bool:
	alpha.call("kotlin_set_import_metadata", "widealpha", order, version)
	beta.call("kotlin_set_import_metadata", "widebeta", -1, 11)
	print("IMPORT_WIDTHS_PHASE ", label)
	filesystem.reimport_files(PackedStringArray([ALPHA, BETA]))
	var a := ResourceLoader.load(ALPHA, "Resource", ResourceLoader.CACHE_MODE_IGNORE)
	var b := ResourceLoader.load(BETA, "Resource", ResourceLoader.CACHE_MODE_IGNORE)
	var artifacts := a != null and b != null and a.resource_name == "alpha" and b.resource_name == "beta"
	print("IMPORT_WIDTHS_STEP ", label, " alpha=", _manifest_version(ALPHA),
		" beta=", _manifest_version(BETA), " artifacts=", artifacts)
	return artifacts


func _presets_at(path: String) -> Array[String]:
	EditorInterface.get_file_system_dock().navigate_to_path(path)
	for frame in range(10):
		await get_tree().process_frame
	var docks := get_tree().root.find_children("*", "ImportDock", true, false)
	if docks.size() != 1:
		return []
	for button in docks[0].find_children("*", "MenuButton", true, false):
		if button.text != "Preset":
			continue
		var popup: PopupMenu = button.get_popup()
		var items: Array[String] = []
		for index in range(popup.item_count):
			if popup.is_item_separator(index):
				break
			items.append(popup.get_item_text(index))
		return items
	return []


func _check_presets(label: String, count: int, expected: Array[String]) -> bool:
	alpha.call("kotlin_set_preset_count", count)
	await _presets_at(BETA)
	var items := await _presets_at(ALPHA)
	var passed := items == expected
	print("IMPORT_WIDTHS_PRESETS ", label, " labels=", ",".join(items), " passed=", passed)
	return passed


func _run() -> void:
	if alpha == null or beta == null:
		print("IMPORT_WIDTHS_RESULT unavailable")
		get_tree().quit(1)
		return
	var filesystem := EditorInterface.get_resource_filesystem()
	var deadline := Time.get_ticks_msec() + 15000
	while Time.get_ticks_msec() < deadline:
		await get_tree().process_frame
		if not filesystem.is_scanning() and FileAccess.file_exists(ALPHA + ".import") and FileAccess.file_exists(BETA + ".import") and FileAccess.file_exists(ICON + ".import"):
			break
	var valid := _batch(filesystem, "ordinary", -2, 7)
	if IMPORTER_SCRIPT.get_extension() == "kt":
		valid = _batch(filesystem, "positive", WRAP - 1, WRAP + 7) and valid
		valid = _batch(filesystem, "negative", -WRAP - 1, -WRAP + 7) and valid
	valid = _batch(filesystem, "recovered", 0, 2147483647) and valid
	valid = await _check_presets("default", 0, ["Default"]) and valid
	if IMPORTER_SCRIPT.get_extension() == "kt":
		valid = await _check_presets("positive", WRAP + 2, ["Default"]) and valid
		valid = await _check_presets("negative", -WRAP + 2, ["Default"]) and valid
	valid = await _check_presets("recovered", 2, ["Plain", "Shout"]) and valid
	await _presets_at(ICON)
	_unregister()
	var quiet := 0
	deadline = Time.get_ticks_msec() + 6000
	while quiet < 60 and Time.get_ticks_msec() < deadline:
		await get_tree().process_frame
		quiet = 0 if filesystem.is_scanning() else quiet + 1
	valid = valid and quiet == 60 and alpha == null and beta == null
	print("IMPORT_WIDTHS_RESULT failures=", 0 if valid else 1)
	get_tree().quit(0 if valid else 1)
