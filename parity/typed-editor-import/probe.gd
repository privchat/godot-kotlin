@tool
extends EditorPlugin

const SCRIPT := "@SCRIPT@"
const SOURCE := "res://reference.r144schema"
const MALFORMED := "res://malformed.r144schema"
const ICON := "res://typed-import-dock.svg"
const OPTION_NAMES := ["enabled", "mode", "basis", "weight", "suffix"]

var importer: EditorImportPlugin

func _enter_tree() -> void:
	var script := load(SCRIPT) as Script
	if script != null and script.can_instantiate() and script.is_tool():
		importer = EditorImportPlugin.new()
		importer.set_script(script)
		add_import_plugin(importer)
	run.call_deferred()


func _exit_tree() -> void:
	unregister()


func unregister() -> void:
	if importer != null:
		remove_import_plugin(importer)
		importer = null


func frames(count: int = 8) -> void:
	for frame in range(count):
		await get_tree().process_frame


func config_for(path: String) -> ConfigFile:
	var cfg := ConfigFile.new()
	return cfg if cfg.load(path + ".import") == OK else null


func imported_text(path: String) -> String:
	var resource := ResourceLoader.load(path, "Resource", ResourceLoader.CACHE_MODE_IGNORE)
	return resource.resource_name if resource != null else ""


func select(path: String) -> void:
	EditorInterface.get_file_system_dock().navigate_to_path(path)
	var docks := get_tree().root.find_children("*", "ImportDock", true, false)
	if docks.size() == 1:
		docks[0].open()
	await frames()


func option_in_dock(name: StringName) -> bool:
	var docks := get_tree().root.find_children("*", "ImportDock", true, false)
	if docks.size() != 1:
		return false
	for inspector in docks[0].find_children("*", "EditorInspector", true, false):
		var edited: Object = inspector.get_edited_object()
		if edited != null:
			for property in edited.get_property_list():
				if property.name == name:
					return true
	return false


func release_ref(reference: WeakRef) -> bool:
	for i in range(20):
		if reference.get_ref() == null:
			return true
		if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
			var gc := Node.new()
			gc.set_script(load("res://scripts/BuildProfileLifetime.cs"))
			gc.call("CollectWrappers")
			gc.free()
		await get_tree().process_frame
	return reference.get_ref() == null


func run() -> void:
	var filesystem := EditorInterface.get_resource_filesystem()
	var deadline := Time.get_ticks_msec() + 16000
	while Time.get_ticks_msec() < deadline:
		await get_tree().process_frame
		if not filesystem.is_scanning() and FileAccess.file_exists(SOURCE + ".import") \
				and FileAccess.file_exists(MALFORMED + ".import") and FileAccess.file_exists(ICON + ".import"):
			break
	var cfg := config_for(SOURCE)
	var malformed_cfg := config_for(MALFORMED)
	if importer == null or cfg == null or malformed_cfg == null:
		print("CSHARP_TYPED_EDITOR_IMPORT_RESULT failures=1")
		get_tree().quit(1)
		return
	var rows: Array = importer.call("_get_import_options", SOURCE, 1)
	var preset: bool = rows.get_typed_builtin() == TYPE_DICTIONARY and rows.size() == 5 \
		and rows[1].property_hint == PROPERTY_HINT_ENUM and rows[1].hint_string == "Plain,Upper" \
		and rows[1].default_value == 1 and rows[1].usage == PROPERTY_USAGE_DEFAULT \
		and typeof(rows[2].default_value) == TYPE_STRING_NAME
	var layout: bool = cfg.get_section_keys("params") == PackedStringArray(OPTION_NAMES) \
		and typeof(cfg.get_value("params", "basis")) == TYPE_STRING_NAME and cfg.get_value("params", "basis") == &"导入" \
		and typeof(cfg.get_value("params", "weight")) == TYPE_FLOAT
	var artifact_path: String = cfg.get_value("remap", "path", "")
	var initial := imported_text(SOURCE) == "导入:example:!:1.25" and not artifact_path.is_empty()
	var empty: bool = not malformed_cfg.has_section("params") and imported_text(MALFORMED) == "empty-schema"

	await select(SOURCE)
	var visible: bool = option_in_dock(&"suffix") and option_in_dock(&"mode") and importer.call("visibility_calls") > 0
	await select(ICON)
	var calls: int = importer.call("import_calls")
	var sequence := FileAccess.get_file_as_bytes(artifact_path)
	cfg.set_value("params", "basis", ["wrong kind"])
	cfg.save(SOURCE + ".import")
	print("TYPED_IMPORT_EXPECTED_INVALID_BEGIN")
	filesystem.reimport_files(PackedStringArray([SOURCE]))
	print("TYPED_IMPORT_EXPECTED_INVALID_END")
	var invalid_cfg := config_for(SOURCE)
	var rejected: bool = invalid_cfg != null and invalid_cfg.get_value("remap", "valid", true) == false \
		and importer.call("import_calls") == calls and FileAccess.get_file_as_bytes(artifact_path) == sequence

	cfg.set_value("params", "basis", &"重绑")
	cfg.set_value("params", "mode", 1)
	cfg.set_value("params", "enabled", false)
	cfg.save(SOURCE + ".import")
	filesystem.reimport_files(PackedStringArray([SOURCE]))
	var updated := config_for(SOURCE)
	var restored: bool = updated != null and updated.get_value("remap", "valid", true) \
		and imported_text(SOURCE) == "重绑:EXAMPLE::1.25" and importer.call("import_calls") == calls + 1 \
		and importer.call("declaration_detached") == true and importer.call("main_thread") == true
	await select(SOURCE)
	var hidden: bool = not option_in_dock(&"suffix") and option_in_dock(&"mode") and importer.call("hidden_calls") > 0
	await select(ICON)
	var reference: WeakRef = weakref(importer)
	unregister()
	await frames()
	var cleanup := await release_ref(reference)
	var passed: bool = preset and layout and initial and empty and visible and rejected and restored and hidden and cleanup
	print("CSHARP_TYPED_EDITOR_IMPORT_SHARED preset=", preset, " metadata=", layout, " artifact=", initial, " empty=", empty,
		" visible=", visible, " rejected=", rejected, " restored=", restored, " hidden=", hidden, " cleanup=", cleanup)
	print("CSHARP_TYPED_EDITOR_IMPORT_RESULT failures=", 0 if passed else 1)
	get_tree().quit(0 if passed else 1)
