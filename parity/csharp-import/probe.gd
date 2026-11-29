@tool
extends EditorPlugin

const FILE := "res://work.kimp"
const MANIFEST := FILE + ".import"
const IMPORTER_SCRIPT := "@SCRIPT@"

var importer: EditorImportPlugin
var registered := false

func _enter_tree() -> void:
	var script := load(IMPORTER_SCRIPT) as Script
	if script != null and script.can_instantiate() and script.is_tool():
		importer = EditorImportPlugin.new()
		importer.set_script(script)
		add_import_plugin(importer)
		registered = true
	_run.call_deferred()

func _exit_tree() -> void:
	_unregister()

func _run() -> void:
	if not registered:
		_finish(false, "tool script unavailable")
		return
	var filesystem := EditorInterface.get_resource_filesystem()
	var deadline := Time.get_ticks_msec() + 15000
	while Time.get_ticks_msec() < deadline:
		await get_tree().process_frame
		if FileAccess.file_exists(MANIFEST) and not filesystem.is_scanning():
			break
	if not _check_artifact("hello"):
		return
	print("CSHARP_IMPORT initial=hello valid_artifact=true generated_file=true")
	var config := ConfigFile.new()
	if config.load(MANIFEST) != OK:
		_finish(false, "missing import sidecar")
		return
	config.set_value("params", "upper", true)
	config.set_value("params", "suffix", "!")
	if config.save(MANIFEST) != OK:
		_finish(false, "could not persist options")
		return
	filesystem.reimport_files(PackedStringArray([FILE]))
	if not _check_artifact("HELLO!"):
		return
	print("CSHARP_IMPORT changed_options=HELLO! valid_artifact=true generated_file=true")
	var source := FileAccess.open(FILE, FileAccess.WRITE)
	if source == null:
		_finish(false, "could not edit source")
		return
	source.store_string("  world\n")
	source.close()
	filesystem.reimport_files(PackedStringArray([FILE]))
	if not _check_artifact("WORLD!"):
		return
	print("CSHARP_IMPORT changed_source=WORLD! valid_artifact=true generated_file=true")
	_unregister()
	print("CSHARP_IMPORT unregistered=", not registered)
	_finish(true, "")

func _check_artifact(expected: String) -> bool:
	var config := ConfigFile.new()
	if config.load(MANIFEST) != OK or not bool(config.get_value("remap", "valid", true)):
		_finish(false, "import sidecar missing or invalid")
		return false
	var artifact: String = config.get_value("remap", "path", "")
	if not artifact.begins_with("res://.godot/imported/") or not FileAccess.file_exists(artifact):
		_finish(false, "imported artifact missing")
		return false
	var generated := artifact.trim_suffix(".res") + ".note.txt"
	if config.get_value("deps", "files", []) != [generated] or \
			not FileAccess.file_exists(generated) or FileAccess.get_file_as_string(generated) != expected:
		_finish(false, "generated file did not survive the importer output Array")
		return false
	var resource := ResourceLoader.load(FILE, "Resource", ResourceLoader.CACHE_MODE_IGNORE)
	var product := ResourceLoader.load(artifact, "Resource", ResourceLoader.CACHE_MODE_IGNORE)
	if resource == null or product == null or resource.resource_name != expected or product.resource_name != expected:
		_finish(false, "expected resource name " + expected)
		return false
	return true

func _unregister() -> void:
	if registered:
		remove_import_plugin(importer)
		registered = false
		importer = null

func _finish(passed: bool, reason: String) -> void:
	# Removing an importer may schedule a scan. Leave time for Godot's deferred
	# editor initialization and file-system workers to settle before headless exit.
	var filesystem := EditorInterface.get_resource_filesystem()
	var quiet_frames := 0
	var deadline := Time.get_ticks_msec() + 12000
	while quiet_frames < 120 and Time.get_ticks_msec() < deadline:
		await get_tree().process_frame
		quiet_frames = 0 if filesystem.is_scanning() else quiet_frames + 1
	if quiet_frames < 120:
		passed = false
		reason = "editor filesystem did not become idle"
	if not passed:
		print("CSHARP_IMPORT_FAIL ", reason)
	print("CSHARP_IMPORT_RESULT failures=", int(not passed))
	get_tree().quit(0 if passed else 1)
