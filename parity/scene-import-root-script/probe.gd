@tool
extends EditorPlugin

const SCRIPT := "@SCRIPT@"
const INPUT := "res://input.r180scene"
const OPTION := "nodes/root_script"
const FIRST := "res://first.gd"
const SECOND := "res://second.gd"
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
		if not filesystem.is_scanning() and FileAccess.file_exists(INPUT + ".import"):
			break
	if importer == null or not FileAccess.file_exists(INPUT + ".import"):
		result(false)
		return
	var calls: int = importer.call(&"import_calls")
	var clear_initial: bool = calls >= 1 and importer.call(&"script_snapshot", calls - 1) == "" \
		and scene_record() == ["", ""] and keep_artifact("clear-initial")
	var assigned: bool = reimport(filesystem, load(FIRST)) \
		and importer.call(&"import_calls") == calls + 1 and scene_record() == [FIRST, "first-marker"] \
		and keep_artifact("assigned")
	var replaced: bool = reimport(filesystem, load(SECOND)) \
		and importer.call(&"import_calls") == calls + 2 and scene_record() == [SECOND, "second-marker"] \
		and keep_artifact("replaced")
	var clear_again: bool = reimport(filesystem, null) \
		and importer.call(&"import_calls") == calls + 3 and scene_record() == ["", ""] \
		and keep_artifact("clear-again")
	var snapshot: bool = importer.call(&"script_snapshot", calls - 1) == "" \
		and importer.call(&"script_snapshot", calls) == FIRST \
		and importer.call(&"script_snapshot", calls + 1) == SECOND \
		and importer.call(&"script_snapshot", calls + 2) == ""
	var lease := weakref(importer)
	unregister()
	var unloaded := await released(lease)
	var cleanup := unloaded and scene_record() == ["", ""]
	print("CSHARP_SCENE_IMPORT_ROOT_SCRIPT clear_initial=", clear_initial, " assign=", assigned,
		" replace=", replaced, " clear_again=", clear_again, " snapshot=", snapshot, " cleanup=", cleanup)
	result(clear_initial and assigned and replaced and clear_again and snapshot and cleanup)

func result(passed: bool) -> void:
	print("CSHARP_SCENE_IMPORT_ROOT_SCRIPT_RESULT failures=", 0 if passed else 1)
	get_tree().quit(0 if passed else 1)

func reimport(filesystem: EditorFileSystem, script: Script) -> bool:
	var cfg := ConfigFile.new()
	if cfg.load(INPUT + ".import") != OK:
		return false
	cfg.set_value("params", OPTION, script)
	if cfg.save(INPUT + ".import") != OK:
		return false
	filesystem.reimport_files(PackedStringArray([INPUT]))
	return true

func keep_artifact(label: String) -> bool:
	var cfg := ConfigFile.new()
	if cfg.load(INPUT + ".import") != OK:
		return false
	var path: String = cfg.get_value("remap", "path", "")
	return not path.is_empty() and DirAccess.copy_absolute(path, "res://artifact-" + label + ".scn") == OK

func scene_record() -> Array:
	var packed := ResourceLoader.load(INPUT, "PackedScene", ResourceLoader.CACHE_MODE_IGNORE) as PackedScene
	if packed == null:
		return []
	var root := packed.instantiate()
	var script := root.get_script() as Script
	var record := [script.resource_path, root.call(&"marker")] if script != null else ["", ""]
	root.free()
	return record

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
