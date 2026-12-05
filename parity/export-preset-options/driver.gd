@tool
extends EditorPlugin

const ENABLED := &"probe/enabled"
const TITLE := &"probe/title"
const BASIS := &"probe/basis"
const PROJECTION := &"probe/projection"
const ORIGINAL_BASIS := Basis(Vector3(1, 0.25, 0), Vector3(0, 2, 0.5), Vector3(0.5, 0, 3))
const SELECTED_BASIS := Basis(Vector3(2, 0, -0.25), Vector3(0.5, 3, 0), Vector3(0, 0.25, 4))
const ORIGINAL_PROJECTION := Projection(
	Vector4(1, 0, 0.25, 0), Vector4(0, 2, 0, 0), Vector4(0, 0, 3, -1), Vector4(0, 0, -2, 1))
const SELECTED_PROJECTION := Projection(
	Vector4(2, 0.5, 0, 0), Vector4(0, 3, -0.25, 0), Vector4(0, 0, 4, -1), Vector4(0, 0, -3, 1))
const VALID_TITLE := "发行候选 π"
const EXPECTED_WARNING := "A title is required.\n"
const SCRIPT_PATH := "res://scripts/kotlin_export_preset_options.kt"

func _enter_tree() -> void:
	_probe.call_deferred()

func _has_option(preset: EditorExportPreset, name: StringName, type: int) -> bool:
	for property in preset.get_property_list():
		if property.name == name:
			return property.type == type
	return false

func _export_refused(platform: EditorExportPlatform, preset: EditorExportPreset, path: String) -> bool:
	return (platform.export_project(preset, true, path, 0, true) == ERR_INVALID_PARAMETER
		and not FileAccess.file_exists(path))

func _verify_options(platform: EditorExportPlatform, preset: EditorExportPreset, clean: EditorExportPreset) -> bool:
	var path := "user://preset-options-%d.pck" % OS.get_process_id()
	var defaults: bool = (_has_option(preset, ENABLED, TYPE_BOOL) and not _has_option(preset, TITLE, TYPE_STRING)
		and preset.get(ENABLED) == false and preset.get(TITLE) == "")
	var math_defaults: bool = _has_option(preset, BASIS, TYPE_BASIS) and _has_option(preset, PROJECTION, TYPE_PROJECTION) \
		and preset.get(BASIS) == ORIGINAL_BASIS and preset.get(PROJECTION) == ORIGINAL_PROJECTION
	defaults = defaults and math_defaults
	var disabled := _export_refused(platform, preset, path)
	preset.set(ENABLED, true)
	var visible := _has_option(preset, TITLE, TYPE_STRING)
	var warning: bool = preset.call("_get_property_warning", TITLE) == EXPECTED_WARNING
	var missing := _export_refused(platform, preset, path)
	preset.set(TITLE, 37)
	var wrong_type := _export_refused(platform, preset, path)
	var wrong_warning: bool = preset.call("_get_property_warning", TITLE) == EXPECTED_WARNING
	preset.set(TITLE, VALID_TITLE)
	var warning_cleared: bool = preset.call("_get_property_warning", TITLE) == ""
	var math_refused := _export_refused(platform, preset, path)
	preset.set(BASIS, SELECTED_BASIS)
	preset.set(PROJECTION, SELECTED_PROJECTION)
	var math_edited: bool = preset.get(BASIS) == SELECTED_BASIS and preset.get(PROJECTION) == SELECTED_PROJECTION
	var math_independent: bool = clean.get(BASIS) == ORIGINAL_BASIS and clean.get(PROJECTION) == ORIGINAL_PROJECTION
	var export_error := platform.export_project(preset, true, path, 0, true)
	var bytes := FileAccess.get_file_as_bytes(path)
	var packaged := math_edited and export_error == OK and bytes.size() > 64 and bytes.slice(0, 4).get_string_from_ascii() == "GDPC"
	var removed := DirAccess.remove_absolute(path) == OK
	preset.set(ENABLED, false)
	var hidden := not _has_option(preset, TITLE, TYPE_STRING)
	var retained: bool = preset.get(TITLE) == VALID_TITLE and clean.get(TITLE) == "" and clean.get(ENABLED) == false \
		and math_independent

	var persisted := false
	var math_persisted := false
	var saved := ConfigFile.new()
	for frame in range(180):
		if saved.load("res://export_presets.cfg") == OK and saved.get_value("preset.0.options", "probe/title", "") == VALID_TITLE:
			var saved_basis: Variant = saved.get_value("preset.0.options", "probe/basis", null)
			var saved_projection: Variant = saved.get_value("preset.0.options", "probe/projection", null)
			math_persisted = typeof(saved_basis) == TYPE_BASIS and saved_basis == SELECTED_BASIS \
				and typeof(saved_projection) == TYPE_PROJECTION and saved_projection == SELECTED_PROJECTION
			persisted = saved.get_value("preset.0.options", "probe/enabled", true) == false and math_persisted
			break
		await get_tree().process_frame
	print("EXPORT_PRESET_OPTIONS_WORKFLOW defaults=", defaults, " visible=", visible, " warnings=", warning and wrong_warning and warning_cleared,
		" refused=", disabled and missing and wrong_type and math_refused, " packed=", packaged, " preserved=", hidden and retained,
		" persisted=", persisted, " cleaned=", removed)
	print("PLATFORM_EXPORT_MATH defaults=", math_defaults, " edited=", math_edited, " refused=", math_refused,
		" independent=", math_independent, " persisted=", math_persisted)
	return (defaults and disabled and visible and warning and missing and wrong_type and wrong_warning and warning_cleared
		and math_refused and packaged and removed and hidden and retained and persisted)

func _verify_rejection(platform: EditorExportPlatform) -> bool:
	platform.call("configure_bad_reply", true)
	var rejected := platform.create_preset()
	var atomic := (not _has_option(rejected, ENABLED, TYPE_BOOL) and not _has_option(rejected, TITLE, TYPE_STRING)
		and rejected.get(ENABLED) == null and rejected.get(TITLE) == null
		and rejected.get(BASIS) == null and rejected.get(PROJECTION) == null)
	platform.call("configure_bad_reply", false)
	var recovered := platform.create_preset()
	var recovery: bool = _has_option(recovered, ENABLED, TYPE_BOOL) and recovered.get(ENABLED) == false \
		and recovered.get(BASIS) == ORIGINAL_BASIS and recovered.get(PROJECTION) == ORIGINAL_PROJECTION
	print("EXPORT_PRESET_OPTIONS_REJECTION atomic=", atomic, " recovery=", recovery)
	return atomic and recovery

func _probe() -> void:
	while EditorInterface.get_resource_filesystem().is_scanning():
		await get_tree().process_frame
	var script := load(SCRIPT_PATH) as Script
	if script == null or not script.can_instantiate():
		print("EXPORT_PRESET_OPTIONS_RESULT failures=1 mount=false")
		get_tree().quit(1)
		return
	var platform := EditorExportPlatformExtension.new()
	platform.set_script(script)
	add_export_platform(platform)
	var presets := platform.get_current_presets()
	for frame in range(120):
		if not presets.is_empty():
			break
		await get_tree().process_frame
		presets = platform.get_current_presets()
	if presets.size() != 1:
		print("EXPORT_PRESET_OPTIONS_RESULT failures=1 preset=false")
		remove_export_platform(platform)
		get_tree().quit(1)
		return
	var preset: EditorExportPreset = presets[0]
	presets.clear()
	var clean := platform.create_preset()
	var passed: bool = await _verify_options(platform, preset, clean)
	if platform.has_method("configure_bad_reply"):
		passed = _verify_rejection(platform) and passed

	var registered_ref: WeakRef = weakref(platform)
	var preset_ref: WeakRef = weakref(preset)
	var independent_ref: WeakRef = weakref(clean)
	remove_export_platform(platform)
	await get_tree().process_frame
	await get_tree().process_frame
	var unregistered := platform.get_current_presets().is_empty()
	var cleanup_called: bool = platform.call("fixture_cleanup_count") == 1
	platform.set_script(null)
	var detached := not platform.has_method("fixture_cleanup_count")
	preset = null
	clean = null
	platform = null
	if SCRIPT_PATH.ends_with(".cs"):
		var disposer := EditorExportPlatformExtension.new()
		disposer.set_script(script)
		disposer.call("dispose_fixture_ref", independent_ref)
		disposer.set_script(null)
	var independent_released: bool = independent_ref.get_ref() == null
	print("EXPORT_PRESET_OPTIONS_RELEASE unregistered=", unregistered, " cleanup=", cleanup_called,
		" detached=", detached, " independent=", independent_released)
	# The editor can still hold the former registered preset/platform after removal, including for stock GDScript.
	print("EXPORT_PRESET_OPTIONS_HOST_LIFETIME platform_released=", registered_ref.get_ref() == null,
		" preset_released=", preset_ref.get_ref() == null)
	passed = passed and unregistered and cleanup_called and detached and independent_released
	print("EXPORT_PRESET_OPTIONS_RESULT failures=", 0 if passed else 1)
	get_tree().quit(0 if passed else 1)
