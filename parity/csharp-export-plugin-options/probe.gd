@tool
extends EditorPlugin

const ENABLED := &"publication/enabled"
const TITLE := &"publication/title"
const LOCK := &"publication/lock"
const POLICY_TITLE := "锁定 β"
const SAVED_TITLE := "Author retained ✓"
const RELEASE_TITLE := "Release π"
const DEBUG_TITLE := "Debug 工具"
const WARNING := "Set a publication title.\n"

func _enter_tree() -> void:
	_probe.call_deferred()

func _has_option(preset: EditorExportPreset, name: StringName, type: int) -> bool:
	for property in preset.get_property_list():
		if property.name == name:
			return property.type == type
	return false

func _pack(platform: EditorExportPlatform, preset: EditorExportPreset, stage: String, debug: bool,
		mode: String, expected: String) -> bool:
	var path := ProjectSettings.globalize_path("user://plugin-options-%d-%s.pck" % [OS.get_process_id(), stage])
	var made := platform.export_pack(preset, debug, path) == OK and FileAccess.file_exists(path)
	var sha256 := FileAccess.get_sha256(path) if made else ""
	var output: Array = []
	var code := OS.execute(OS.get_executable_path(),
		["--headless", "--audio-driver", "Dummy", "--quit-after", "120", "--main-pack", path, "--", mode, expected], output, true) if made else -1
	var removed := DirAccess.remove_absolute(path) == OK if made else true
	var passed := made and code == 0 and removed and "PLUGIN_OPTIONS_PRODUCT matched=true" in "\n".join(output)
	if passed:
		print("PLUGIN_OPTIONS_PACK stage=", stage, " child_exit=", code, " removed=", removed, " sha256=", sha256)
	else:
		print("PLUGIN_OPTIONS_PACK_FAIL stage=", stage, " code=", code, " output=", output)
	return passed

func _probe() -> void:
	var fs := EditorInterface.get_resource_filesystem()
	for frame in range(180):
		if not fs.is_scanning():
			break
		await get_tree().process_frame
	var script := load("@SCRIPT@") as Script
	var platform := preload("res://platform.gd").new() as EditorExportPlatformExtension
	if script == null or not script.is_tool() or not script.can_instantiate():
		print("CSHARP_EXPORT_PLUGIN_OPTIONS_RESULT failures=1 mount=false")
		get_tree().quit(1)
		return
	platform.set_meta(&"publication_options_fixture", true)
	var exporter := EditorExportPlugin.new()
	exporter.set_script(script)
	var owner_id := exporter.get_instance_id()
	add_export_plugin(exporter)
	add_export_platform(platform)
	var presets := platform.get_current_presets()
	for frame in range(120):
		if not presets.is_empty():
			break
		await get_tree().process_frame
		presets = platform.get_current_presets()
	if presets.size() != 1:
		print("CSHARP_EXPORT_PLUGIN_OPTIONS_RESULT failures=1 preset=false")
		remove_export_plugin(exporter)
		remove_export_platform(platform)
		get_tree().quit(1)
		return
	var preset: EditorExportPreset = presets[0]
	presets.clear()
	var fresh := platform.create_preset()
	var defaults: bool = (_has_option(preset, ENABLED, TYPE_BOOL) and not _has_option(preset, TITLE, TYPE_STRING)
		and preset.get(ENABLED) == false and preset.get(TITLE) == "" and preset.get(LOCK) == false)
	var changes := [0]
	preset.property_list_changed.connect(func(): changes[0] += 1)
	preset.set(ENABLED, true)
	var visible: bool = changes[0] > 0 and _has_option(preset, TITLE, TYPE_STRING)
	var warning: bool = preset.call("_get_property_warning", TITLE) == WARNING
	preset.set(TITLE, 17)
	var wrong: bool = preset.call("_get_property_warning", TITLE) == WARNING
	var refused := _pack(platform, preset, "wrong", true, "debug", "")
	preset.set(TITLE, DEBUG_TITLE)
	var clear: bool = preset.call("_get_property_warning", TITLE) == ""
	var debug_pack := _pack(platform, preset, "debug", true, "debug", "debug:" + DEBUG_TITLE)
	preset.set(TITLE, RELEASE_TITLE)
	var release_pack := _pack(platform, preset, "release", false, "release", "release:" + RELEASE_TITLE)
	preset.set(ENABLED, false)
	var isolated: bool = (not _has_option(preset, TITLE, TYPE_STRING) and preset.get(TITLE) == RELEASE_TITLE
		and fresh.get(ENABLED) == false and fresh.get(TITLE) == "")
	preset.set(LOCK, true)
	var locked: bool = (preset.get(TITLE) == POLICY_TITLE and preset.get(ENABLED) == true
		and not _has_option(preset, TITLE, TYPE_STRING) and not _has_option(preset, ENABLED, TYPE_BOOL)
		and preset.call("_get_property_warning", TITLE) == "")
	preset.set(TITLE, SAVED_TITLE)
	locked = locked and preset.get(TITLE) == POLICY_TITLE and preset.get(ENABLED) == true
	var locked_pack := _pack(platform, preset, "locked", false, "release", "release:" + POLICY_TITLE)
	var persisted := false
	var config := ConfigFile.new()
	for frame in range(150):
		if (config.load("res://export_presets.cfg") == OK
			and config.get_value("preset.0.options", str(TITLE), "") == SAVED_TITLE
			and config.get_value("preset.0.options", str(LOCK), false) == true):
			persisted = config.get_value("preset.0.options", str(ENABLED), true) == false
			break
		await get_tree().process_frame
	var override_refused := true
	if exporter.has_method("configure_bad_override"):
		for mode in [1, 2, 3]:
			exporter.call("configure_bad_override", mode)
			preset.set(LOCK, true)
			override_refused = override_refused and preset.get(TITLE) == SAVED_TITLE and preset.get(ENABLED) == false
		exporter.call("configure_bad_override", 0)
		preset.set(LOCK, true)
		override_refused = override_refused and preset.get(TITLE) == POLICY_TITLE and preset.get(ENABLED) == true
		print("CSHARP_EXPORT_PLUGIN_OPTIONS_OVERRIDE_REJECTION atomic=", override_refused)
	preset.set(LOCK, false)
	var restored: bool = (preset.get(TITLE) == SAVED_TITLE and preset.get(ENABLED) == false
		and _has_option(preset, ENABLED, TYPE_BOOL) and not _has_option(preset, TITLE, TYPE_STRING))
	preset.set(ENABLED, true)
	restored = restored and _has_option(preset, TITLE, TYPE_STRING) and preset.call("_get_property_warning", TITLE) == ""
	preset.set(ENABLED, false)
	var rejected := true
	if exporter.has_method("configure_bad_reply"):
		for mode in [1, 2]:
			exporter.call("configure_bad_reply", mode)
			var invalid := platform.create_preset()
			rejected = invalid.get(ENABLED) == null and invalid.get(TITLE) == null and rejected
		exporter.call("configure_bad_reply", 0)
		var recovered := platform.create_preset()
		rejected = rejected and recovered.get(ENABLED) == false and recovered.get(TITLE) == ""
		print("CSHARP_EXPORT_PLUGIN_OPTIONS_REJECTION atomic=", rejected)
	remove_export_plugin(exporter)
	if "@SCRIPT@".ends_with(".cs"):
		exporter.call("dispose_reference")
	exporter = null
	await get_tree().process_frame
	var released := not is_instance_id_valid(owner_id)
	var clean := platform.create_preset()
	var unregistered: bool = clean.get(TITLE) == null and clean.get(ENABLED) == null
	unregistered = unregistered and _pack(platform, preset, "clean", true, "none", "")
	remove_export_platform(platform)
	var passed := defaults and visible and warning and wrong and clear and refused and debug_pack and release_pack and isolated and locked and locked_pack and persisted and restored and unregistered and released and rejected and override_refused
	print("CSHARP_EXPORT_PLUGIN_OPTIONS_WORKFLOW defaults=", defaults, " visible=", visible, " warnings=", warning and wrong and clear,
		" refused=", refused, " debug=", debug_pack, " release=", release_pack, " isolated=", isolated,
		" locked=", locked and locked_pack, " persisted=", persisted, " restored=", restored, " unregistered=", unregistered, " released=", released)
	print("CSHARP_EXPORT_PLUGIN_OPTIONS_RESULT failures=", 0 if passed else 1)
	get_tree().quit(0 if passed else 1)
