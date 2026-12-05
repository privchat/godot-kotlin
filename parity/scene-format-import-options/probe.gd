@tool
extends EditorPlugin

const SCRIPT := "@SCRIPT@"
const INPUTS := ["res://visible.r156scene", "res://hidden.r156scene", "res://duplicate.r156scene", "res://wide_flags.r156scene", "res://overflow.r156scene"]
const MODE := &"r156/layout"
const LABEL := &"r156/label"
const DEFAULT_MATH := {
	"offset": Vector2(0.25, -0.5),
	"extent": Vector2i(2, 3),
	"direction": Vector3(-1, 0.5, 0.25),
	"anchor": Vector3i(-2147483648, 0, 2147483647),
	"region": Rect2i(1, 2, 3, 4),
	"tint": Color.RED,
}
const EDITED_MATH := {
	"offset": Vector2(-0.75, 0.5),
	"extent": Vector2i(4, 7),
	"direction": Vector3(0.5, -0.25, -1),
	"anchor": Vector3i(2147483647, 1, -2147483648),
	"region": Rect2i(-1, 6, 2, 3),
	"tint": Color.LIME,
}
const PARK := "res://park.svg"
var importer: EditorSceneFormatImporter

func _enter_tree() -> void:
	var script := load(SCRIPT) as Script
	if script != null and script.can_instantiate() and script.is_tool():
		importer = EditorSceneFormatImporter.new()
		importer.set_script(script)
		add_scene_format_importer_plugin(importer)
	run.call_deferred()

func _exit_tree() -> void:
	unregister()

func unregister() -> void:
	if importer != null:
		remove_scene_format_importer_plugin(importer)
		importer = null

func run() -> void:
	var filesystem := EditorInterface.get_resource_filesystem()
	var deadline := Time.get_ticks_msec() + 16000
	while Time.get_ticks_msec() < deadline:
		await get_tree().process_frame
		if not filesystem.is_scanning() and INPUTS.all(func(path: String): return config(path) != null) \
				and FileAccess.file_exists(PARK + ".import"):
			break
	if importer == null or not INPUTS.all(func(path: String): return config(path) != null):
		result(false)
		return
	var visible_path: String = INPUTS[0]
	var hidden_path: String = INPUTS[1]
	var initial := config(visible_path)
	var types: bool = native_schema_signature() and typeof(initial.get_value("params", MODE)) == TYPE_INT \
		and initial.get_value("params", MODE) == 0 and typeof(initial.get_value("params", LABEL)) == TYPE_STRING_NAME \
		and initial.get_value("params", LABEL) == &"装配" and settings_match(initial, DEFAULT_MATH)
	var first: bool = scene_record(visible_path) == [&"BasicScene", &"装配"] \
		and scene_record(hidden_path) == [&"BasicScene", &"装配"] \
		and scene_math(visible_path, DEFAULT_MATH) and scene_math(hidden_path, DEFAULT_MATH)
	var duplicate: bool = no_custom_options(config(INPUTS[2])) and scene_record(INPUTS[2]) == [&"NoOptions", &""]
	var wide: bool = no_custom_options(config(INPUTS[3])) and scene_record(INPUTS[3]) == [&"NoOptions", &""]
	var overflow: bool = no_custom_options(config(INPUTS[4])) and scene_record(INPUTS[4]) == [&"NoOptions", &""]
	await select(visible_path)
	var visible: bool = enum_visible() and not property(LABEL).is_empty() and importer.call(&"visible_count") > 0 and inspector_math(DEFAULT_MATH)
	await select(hidden_path)
	var hidden: bool = enum_visible() and property(LABEL).is_empty() and importer.call(&"hidden_count") > 0
	await select(PARK)
	var calls: int = importer.call(&"import_calls")
	initial.set_value("params", MODE, 1)
	initial.set_value("params", LABEL, &"制成")
	for key in EDITED_MATH:
		initial.set_value("params", "r156/" + key, EDITED_MATH[key])
	var saved := initial.save(visible_path + ".import") == OK
	filesystem.reimport_files(PackedStringArray([visible_path]))
	var updated := config(visible_path)
	var changed: bool = saved and updated.get_value("params", MODE) == 1 \
		and updated.get_value("params", LABEL) == &"制成" and importer.call(&"import_calls") == calls + 1 \
		and scene_record(visible_path) == [&"WideScene", &"制成"] \
		and settings_match(updated, EDITED_MATH) and scene_math(visible_path, EDITED_MATH)
	var lease := weakref(importer)
	unregister()
	var unloaded := await released(lease)
	var cleanup: bool = unloaded and scene_record(visible_path) == [&"WideScene", &"制成"] and scene_math(visible_path, EDITED_MATH)
	print("CSHARP_SCENE_FORMAT_IMPORT_OPTIONS_SHARED types=", types, " first=", first, " duplicate=", duplicate,
		" wide=", wide, " overflow=", overflow, " visible=", visible, " hidden=", hidden, " changed=", changed, " cleanup=", cleanup)
	result(types and first and duplicate and wide and overflow and visible and hidden and changed and cleanup)

func result(passed: bool) -> void:
	print("CSHARP_SCENE_FORMAT_IMPORT_OPTIONS_RESULT failures=", 0 if passed else 1)
	get_tree().quit(0 if passed else 1)

func native_schema_signature() -> bool:
	for method in importer.get_method_list():
		if method.name == &"_get_import_options" and method.args.size() == 1:
			return method.args[0].type == TYPE_STRING and method["return"].type == TYPE_NIL
	return false

func config(path: String) -> ConfigFile:
	if not FileAccess.file_exists(path + ".import"):
		return null
	var cfg := ConfigFile.new()
	return cfg if cfg.load(path + ".import") == OK else null

func no_custom_options(cfg: ConfigFile) -> bool:
	if cfg.has_section_key("params", MODE) or cfg.has_section_key("params", LABEL):
		return false
	for key in DEFAULT_MATH:
		if cfg.has_section_key("params", "r156/" + key):
			return false
	return true

func settings_match(cfg: ConfigFile, expected: Dictionary) -> bool:
	for key in expected:
		var value: Variant = cfg.get_value("params", "r156/" + key, null)
		if typeof(value) != typeof(expected[key]) or value != expected[key]:
			return false
	return true

func scene_math(path: String, expected: Dictionary) -> bool:
	var packed := ResourceLoader.load(path, "PackedScene", ResourceLoader.CACHE_MODE_IGNORE) as PackedScene
	if packed == null:
		return false
	var scene := packed.instantiate()
	var matched := true
	for key in expected:
		var value: Variant = scene.get_meta(key, null) if scene.has_meta(key) else null
		matched = matched and typeof(value) == typeof(expected[key]) and value == expected[key]
	scene.free()
	return matched

func inspector_math(expected: Dictionary) -> bool:
	for key in expected:
		var definition := property(StringName("r156/" + key))
		if definition.is_empty() or definition.type != typeof(expected[key]):
			return false
	return true

func scene_record(path: String) -> Array[StringName]:
	var packed := ResourceLoader.load(path, "PackedScene", ResourceLoader.CACHE_MODE_IGNORE) as PackedScene
	if packed == null:
		return []
	var scene := packed.instantiate()
	var record: Array[StringName] = [scene.name, scene.get_child(0).name if scene.get_child_count() == 1 else &""]
	scene.free()
	return record

func select(path: String) -> void:
	EditorInterface.get_file_system_dock().navigate_to_path(path)
	var docks := get_tree().root.find_children("*", "ImportDock", true, false)
	if docks.size() == 1:
		docks[0].open()
	for frame in range(8):
		await get_tree().process_frame

func property(name: StringName) -> Dictionary:
	var docks := get_tree().root.find_children("*", "ImportDock", true, false)
	if docks.size() != 1:
		return {}
	for inspector in docks[0].find_children("*", "EditorInspector", true, false):
		var edited: Object = inspector.get_edited_object()
		if edited != null:
			for candidate in edited.get_property_list():
				if candidate.name == name:
					return candidate
	return {}

func enum_visible() -> bool:
	var definition := property(MODE)
	return not definition.is_empty() and definition.type == TYPE_INT \
		and definition.hint == PROPERTY_HINT_ENUM and definition.hint_string == "Basic,Wide"

func released(reference: WeakRef) -> bool:
	for tick in range(20):
		if reference.get_ref() == null:
			return true
		if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
			var collector := Node.new()
			collector.set_script(load("res://scripts/BuildProfileLifetime.cs"))
			collector.call("CollectWrappers")
			collector.free()
		await get_tree().process_frame
	return reference.get_ref() == null
