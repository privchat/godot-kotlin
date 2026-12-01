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
	if not _check_platform_outputs(filesystem):
		return
	if IMPORTER_SCRIPT.get_extension() == "kt" and OS.get_environment("GODOT_KOTLIN_REJECT_IMPORT_OUTPUTS") == "1":
		if not _check_rejected_outputs(filesystem, "res://editor_import_rejected_output.kimp", "error"):
			return
		if not _check_rejected_outputs(filesystem, "res://editor_import_throw_output.kimp", "throw"):
			return
	if IMPORTER_SCRIPT.get_extension() == "kt" and OS.get_environment("GODOT_KOTLIN_IMPORT_ERROR_WIDTHS") == "1":
		if not _check_import_error_widths(filesystem):
			return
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

func _check_platform_outputs(filesystem: EditorFileSystem) -> bool:
	var path := "res://editor_import_platform_output.kimp"
	if not _import_new_source(filesystem, path, "select by operating system"):
		return false
	var config := ConfigFile.new()
	if config.load(path + ".import") != OK or not bool(config.get_value("remap", "valid", true)):
		_finish(false, "platform variants metadata missing or invalid")
		return false
	var windows: String = config.get_value("remap", "path.windows", "")
	var macos: String = config.get_value("remap", "path.macos", "")
	if not windows.ends_with(".windows.res") or not macos.ends_with(".macos.res") or \
			config.has_section_key("remap", "path") or config.get_value("deps", "dest_files", []) != [windows, macos]:
		_finish(false, "expected two feature-qualified destinations and no fallback")
		return false
	var win_product := ResourceLoader.load(windows, "Resource", ResourceLoader.CACHE_MODE_IGNORE)
	var mac_product := ResourceLoader.load(macos, "Resource", ResourceLoader.CACHE_MODE_IGNORE)
	var by_feature := ResourceLoader.load(path, "Resource", ResourceLoader.CACHE_MODE_IGNORE)
	if win_product == null or mac_product == null or by_feature == null or \
			win_product.resource_name != "WINDOWS_ONLY" or mac_product.resource_name != "MACOS_ONLY" or \
			by_feature.resource_name != "MACOS_ONLY":
		_finish(false, "macOS did not select its own imported resource while both variants existed")
		return false
	print("CSHARP_IMPORT platform_variants=2 selected=MACOS_ONLY fallback=false")
	return true

func _import_new_source(filesystem: EditorFileSystem, path: String, text: String) -> bool:
	var source := FileAccess.open(path, FileAccess.WRITE)
	if source == null:
		_finish(false, "could not create import source " + path)
		return false
	source.store_string(text)
	source.close()
	filesystem.update_file(path)
	filesystem.reimport_files(PackedStringArray([path]))
	return true

func _rejected_output_state(path: String) -> Array[bool]:
	var config := ConfigFile.new()
	var unavailable: bool = config.load(path + ".import") == OK and not bool(config.get_value("remap", "valid", true))
	var unpublished: bool = unavailable and not config.has_section_key("deps", "files") and \
		not config.has_section_key("deps", "dest_files") and not config.has_section_key("remap", "path.rejected_platform")
	var expired: bool = importer.call("rejected_import_closed_outputs")
	return [unavailable, unpublished, expired]


func _check_rejected_outputs(filesystem: EditorFileSystem, path: String, kind: String) -> bool:
	if not _import_new_source(filesystem, path, "rejected"):
		return false
	var state := _rejected_output_state(path)
	var unavailable := state[0]
	var unpublished := state[1]
	var expired := state[2]
	print("EDITOR_IMPORT_OUTPUT_SCOPE kind=", kind, " invalid=", unavailable, " unpublished=", unpublished, " expired=", expired)
	if not unpublished or not expired:
		_finish(false, "failed import published outputs or left its carriers writable")
		return false
	return true

func _check_import_error_widths(filesystem: EditorFileSystem) -> bool:
	var passed := true
	for index in range(6):
		var path := "res://editor_import_wide_%d.kimp" % index
		if not _import_new_source(filesystem, path, "rejected"):
			return false
		var state := _rejected_output_state(path)
		var platform_variants: Array[String] = []
		var generated: Array[String] = []
		var code: Variant = importer.call("_import", path, "user://discarded", {}, platform_variants, generated)
		var direct: bool = (
			code == FAILED and platform_variants.is_empty() and generated.is_empty()
			and importer.call("rejected_import_closed_outputs")
		)
		print("EDITOR_IMPORT_WIDTHS case=", index, " metadata=", state, " direct=", code, " clean=", direct)
		passed = passed and state == [true, true, true] and direct
	if not passed:
		_finish(false, "invalid callback error or ownership escaped the importer boundary")
	return passed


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
