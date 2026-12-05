@tool
extends EditorPlugin

const ENABLED := &"publication/enabled"
const TITLE := &"publication/title"
const LOCK := &"publication/lock"
const BUILD := &"publication/build_sequence"
const QUALITY := &"publication/quality"
const RESOLUTION := &"publication/resolution"
const FORMAT := &"publication/format"
const ACCENT := &"publication/accent"
const CROP := &"publication/crop"
const POSE := &"publication/pose"
const PROFILE_OPTIONS := [
	BUILD, QUALITY, RESOLUTION, FORMAT, ACCENT, CROP, POSE,
	&"publication/math_bounds",
	&"publication/math_weights",
	&"publication/math_grid",
	&"publication/math_rotation",
	&"publication/math_clip_plane",
	&"publication/math_volume",
	&"publication/math_canvas",
	&"publication/math_axes",
	&"publication/math_frustum",
	&"publication/math_offset",
	&"publication/math_direction",
	&"publication/math_anchor",
]
const STOCK_PROFILE := [
	9007199254740993, 0.25, Vector2i(1280, 720), 1,
	Color(1.5, 0.25, 0.5), Rect2i(-2, 3, 4, 5),
	Transform3D(Vector3(1, 0.25, 0), Vector3(0, 2, 0), Vector3(0, 0, 3), Vector3(2, -4, 6.25)),
	Rect2(0.25, -0.5, 4, 2),
	Vector4(-0.5, 0.25, 1, -2),
	Vector4i(-2147483648, -3, 2, 2147483647),
	Quaternion(0, 0, 0, 1),
	Plane(1, 0, 0, -2.5),
	AABB(Vector3(1, 2, 3), Vector3(4, 5, 6)),
	Transform2D(Vector2(1, 0), Vector2(0, 2), Vector2(3, -4)),
	Basis(Vector3(1, 0.25, 0), Vector3(0, 2, 0.5), Vector3(0.5, 0, 3)),
	Projection(Vector4(1, 0, 0.25, 0), Vector4(0, 2, 0, 0), Vector4(0, 0, 3, -1), Vector4(0, 0, -2, 1)),
	Vector2(0.25, -0.5),
	Vector3(-1, 0.5, 0.25),
	Vector3i(-2147483648, 0, 2147483647),
]
const USER_PROFILE := [
	9223372036854775807, 0.75, Vector2i(1920, 1080), 2,
	Color(2.25, 0.5, 0.25), Rect2i(1, -5, 9, 2),
	Transform3D(Vector3(2, -0.5, 0), Vector3(0, 3, 0), Vector3(0, 0, 4), Vector3(-3, 2, -1.25)),
	Rect2(-1.5, 2.25, 3, 7),
	Vector4(2, -0.25, 0.5, 1),
	Vector4i(2147483647, 5, -7, -2147483648),
	Quaternion(0.5, -0.5, 0.5, 0.5),
	Plane(0, -1, 0, 1.25),
	AABB(Vector3(-5, 0.5, -2), Vector3(6, 4, 2)),
	Transform2D(Vector2(0, 1), Vector2(-1, 0), Vector2(-2, 2.5)),
	Basis(Vector3(2, 0, -0.25), Vector3(0.5, 3, 0), Vector3(0, 0.25, 4)),
	Projection(Vector4(2, 0.5, 0, 0), Vector4(0, 3, -0.25, 0), Vector4(0, 0, 4, -1), Vector4(0, 0, -3, 1)),
	Vector2(-0.75, 0.5),
	Vector3(0.5, -0.25, -1),
	Vector3i(2147483647, 1, -2147483648),
]
const POLICY_PROFILE := [
	9223372036854775806, 0.5, Vector2i(640, 360), 0,
	Color(0.75, 0.75, 0.25), Rect2i(0, 1, 8, 2),
	Transform3D(Vector3(1, 0.5, 0), Vector3(0, 1, 0), Vector3(0, 0, 1), Vector3(1, 2, 8.5)),
	Rect2(0.25, -0.5, 4, 2),
	Vector4(-0.5, 0.25, 1, -2),
	Vector4i(-2147483648, -3, 2, 2147483647),
	Quaternion(0, 0, 0, 1),
	Plane(1, 0, 0, -2.5),
	AABB(Vector3(1, 2, 3), Vector3(4, 5, 6)),
	Transform2D(Vector2(1, 0), Vector2(0, 2), Vector2(3, -4)),
	Basis(Vector3(1, 0.25, 0), Vector3(0, 2, 0.5), Vector3(0.5, 0, 3)),
	Projection(Vector4(1, 0, 0.25, 0), Vector4(0, 2, 0, 0), Vector4(0, 0, 3, -1), Vector4(0, 0, -2, 1)),
	Vector2(0.25, -0.5),
	Vector3(-1, 0.5, 0.25),
	Vector3i(-2147483648, 0, 2147483647),
]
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

func _option_hint(preset: EditorExportPreset, option: StringName, type: int, hint: int, text: String) -> bool:
	for info in preset.get_property_list():
		if info.name == option:
			return info.type == type and info.hint == hint and info.hint_string == text
	return false

func _profile(preset: EditorExportPreset) -> Array:
	return PROFILE_OPTIONS.map(func(name): return preset.get(name))

func _visible_profile(preset: EditorExportPreset) -> bool:
	for index in range(7, PROFILE_OPTIONS.size()):
		if not _has_option(preset, PROFILE_OPTIONS[index], typeof(STOCK_PROFILE[index])):
			return false
	return (_has_option(preset, BUILD, TYPE_INT)
		and _has_option(preset, RESOLUTION, TYPE_VECTOR2I)
		and _has_option(preset, ACCENT, TYPE_COLOR) and _has_option(preset, CROP, TYPE_RECT2I)
		and _has_option(preset, POSE, TYPE_TRANSFORM3D)
		and _option_hint(preset, QUALITY, TYPE_FLOAT, PROPERTY_HINT_RANGE, "0.0,1.0,0.25")
		and _option_hint(preset, FORMAT, TYPE_INT, PROPERTY_HINT_ENUM, "Fast,Balanced,Compact"))

func _pack(platform: EditorExportPlatform, preset: EditorExportPreset, stage: String, debug: bool,
		mode: String, expected: String) -> bool:
	var path := ProjectSettings.globalize_path("user://plugin-options-%d-%s.pck" % [OS.get_process_id(), stage])
	var made := platform.export_pack(preset, debug, path) == OK and FileAccess.file_exists(path)
	var sha256 := FileAccess.get_sha256(path) if made else ""
	var output: Array = []
	var code := OS.execute(OS.get_executable_path(),
		["--headless", "--disable-crash-handler", "--audio-driver", "Dummy", "--quit-after", "120", "--main-pack", path, "--", mode, expected], output, true) if made else -1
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
	var typed_defaults := _profile(preset) == STOCK_PROFILE and _visible_profile(preset)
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
	var debug_pack := _pack(platform, preset, "debug", true, "debug", "debug:" + DEBUG_TITLE + "|9007199254740993|25|1280x720|1|150|-2,3/4x5|25,625|math=16")
	preset.set(QUALITY, 1)
	var wrong_profile := _pack(platform, preset, "wrong-profile", true, "debug", "")
	preset.set(TITLE, RELEASE_TITLE)
	for index in PROFILE_OPTIONS.size():
		preset.set(PROFILE_OPTIONS[index], USER_PROFILE[index])
	var edited := _profile(preset) == USER_PROFILE and _profile(fresh) == STOCK_PROFILE
	var release_pack := _pack(platform, preset, "release", false, "release", "release:" + RELEASE_TITLE + "|9223372036854775807|75|1920x1080|2|225|1,-5/9x2|-50,-125|math=16")
	preset.set(ENABLED, false)
	var isolated: bool = (not _has_option(preset, TITLE, TYPE_STRING) and preset.get(TITLE) == RELEASE_TITLE
		and fresh.get(ENABLED) == false and fresh.get(TITLE) == "")
	preset.set(LOCK, true)
	var locked: bool = (preset.get(TITLE) == POLICY_TITLE and preset.get(ENABLED) == true
		and not _has_option(preset, TITLE, TYPE_STRING) and not _has_option(preset, ENABLED, TYPE_BOOL)
		and preset.call("_get_property_warning", TITLE) == "" and _profile(preset) == POLICY_PROFILE)
	locked = locked and preset.get_property_list().all(func(info): return not PROFILE_OPTIONS.has(info.name))
	preset.set(TITLE, SAVED_TITLE)
	locked = locked and preset.get(TITLE) == POLICY_TITLE and preset.get(ENABLED) == true
	var locked_pack := _pack(platform, preset, "locked", false, "release", "release:" + POLICY_TITLE + "|9223372036854775806|50|640x360|0|75|0,1/8x2|50,850|math=16")
	var persisted := false
	var config := ConfigFile.new()
	for frame in range(150):
		if (config.load("res://export_presets.cfg") == OK
			and config.get_value("preset.0.options", str(TITLE), "") == SAVED_TITLE
			and config.get_value("preset.0.options", str(LOCK), false) == true):
			persisted = config.get_value("preset.0.options", str(ENABLED), true) == false
			for index in PROFILE_OPTIONS.size():
				var stored: Variant = config.get_value("preset.0.options", str(PROFILE_OPTIONS[index]), null)
				persisted = persisted and typeof(stored) == typeof(USER_PROFILE[index]) and stored == USER_PROFILE[index]
			break
		await get_tree().process_frame
	var override_refused := true
	if exporter.has_method("configure_bad_override"):
		for mode in [1, 2, 3, 4, 5]:
			exporter.call("configure_bad_override", mode)
			preset.set(LOCK, true)
			override_refused = (override_refused and preset.get(TITLE) == SAVED_TITLE
				and preset.get(ENABLED) == false and _profile(preset) == USER_PROFILE)
		exporter.call("configure_bad_override", 0)
		preset.set(LOCK, true)
		override_refused = (override_refused and preset.get(TITLE) == POLICY_TITLE
			and preset.get(ENABLED) == true and _profile(preset) == POLICY_PROFILE)
		print("CSHARP_EXPORT_PLUGIN_OPTIONS_OVERRIDE_REJECTION atomic=", override_refused)
	preset.set(LOCK, false)
	var restored: bool = (preset.get(TITLE) == SAVED_TITLE and preset.get(ENABLED) == false
		and _has_option(preset, ENABLED, TYPE_BOOL) and not _has_option(preset, TITLE, TYPE_STRING)
		and _visible_profile(preset) and _profile(preset) == USER_PROFILE)
	preset.set(ENABLED, true)
	restored = restored and _has_option(preset, TITLE, TYPE_STRING) and preset.call("_get_property_warning", TITLE) == ""
	preset.set(ENABLED, false)
	var rejected := true
	if exporter.has_method("configure_bad_reply"):
		for mode in [1, 2, 3, 4, 5, 6]:
			exporter.call("configure_bad_reply", mode)
			var invalid := platform.create_preset()
			rejected = (invalid.get(ENABLED) == null and invalid.get(TITLE) == null
				and _profile(invalid).all(func(value): return value == null) and rejected)
		exporter.call("configure_bad_reply", 0)
		var recovered := platform.create_preset()
		rejected = (rejected and recovered.get(ENABLED) == false and recovered.get(TITLE) == ""
			and _profile(recovered) == STOCK_PROFILE and _visible_profile(recovered))
		print("CSHARP_EXPORT_PLUGIN_OPTIONS_REJECTION atomic=", rejected)
	remove_export_plugin(exporter)
	if "@SCRIPT@".ends_with(".cs"):
		exporter.call("dispose_reference")
	exporter = null
	await get_tree().process_frame
	var released := not is_instance_id_valid(owner_id)
	var clean := platform.create_preset()
	var unregistered: bool = clean.get(TITLE) == null and clean.get(ENABLED) == null and _profile(clean).all(func(value): return value == null)
	unregistered = unregistered and _pack(platform, preset, "clean", true, "none", "")
	remove_export_platform(platform)
	var passed := defaults and visible and warning and wrong and clear and refused and debug_pack and release_pack and isolated and locked and locked_pack and persisted and restored and unregistered and released and rejected and override_refused and typed_defaults and edited and wrong_profile
	print("CSHARP_EXPORT_PLUGIN_OPTIONS_WORKFLOW defaults=", defaults, " visible=", visible, " warnings=", warning and wrong and clear,
		" refused=", refused and wrong_profile, " debug=", debug_pack, " release=", release_pack, " isolated=", isolated,
		" typed=", typed_defaults and edited, " locked=", locked and locked_pack, " persisted=", persisted, " restored=", restored, " unregistered=", unregistered, " released=", released)
	print("EXPORT_OPTIONS_MATH shapes=", PROFILE_OPTIONS.size() - 3, " authored=", edited and persisted,
		" effective=", locked and locked_pack, " independent=", typed_defaults and edited and restored)
	print("CSHARP_EXPORT_PLUGIN_OPTIONS_RESULT failures=", 0 if passed else 1)
	get_tree().quit(0 if passed else 1)
