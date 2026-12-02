@tool
extends EditorPlugin

class FilePlatform extends EditorExportPlatformExtension:
	var worker: Node
	var phase := ""
	func _get_name() -> String:
		return "Export Stream 148"

	func _get_os_name() -> String:
		return "macOS"

	func _get_platform_features() -> PackedStringArray:
		return ["stream"]

	func _get_preset_features(_preset: EditorExportPreset) -> PackedStringArray:
		return []

	func _get_export_options() -> Array[Dictionary]:
		return [{ "name": "stream/enabled", "type": TYPE_BOOL, "default_value": true }]

	func _export_project(preset: EditorExportPreset, debug: bool, _path: String, _flags: int) -> Error:
		if not debug:
			return ERR_INVALID_PARAMETER
		var good: bool
		if phase == "legacy":
			good = worker.call("legacy_continues", self, preset)
		else:
			good = worker.call("run_round", self, preset, phase)
		return OK if good else FAILED


class Sidecar extends EditorExportPlugin:
	var begins := 0
	var ends := 0

	func _export_begin(_features: PackedStringArray, _debug: bool, _path: String, _flags: int) -> void:
		begins += 1

	func _export_end() -> void:
		ends += 1

	func _get_name() -> String:
		return "Stream 148 sidecar"

	func _export_file(path: String, _type: String, _features: PackedStringArray) -> void:
		if path != "res://fixture/export_anchor.tscn":
			return
		add_shared_object("res://fixture/libsample.dylib", PackedStringArray(["arm64", "macos"]), "tooling/r148")
		add_file("res://fixture/sidecar.bin", PackedByteArray([255, 0, 128, 127]), false)


var platform: FilePlatform
var sidecar: Sidecar


func _enter_tree() -> void:
	platform = FilePlatform.new()
	add_export_platform(platform)
	_run.call_deferred()


func _reset_sidecar() -> void:
	if sidecar != null:
		remove_export_plugin(sidecar)
	sidecar = Sidecar.new()
	add_export_plugin(sidecar)


func _run() -> void:
	for frame in range(15):
		await get_tree().process_frame
	var presets := platform.get_current_presets()
	if presets.size() != 1:
		print("CSHARP_EDITOR_EXPORT_FILES_RESULT failures=1 presets=%s" % presets.size())
		get_tree().quit(1)
		return
	var worker := Node.new()
	worker.set_script(load("@SCRIPT@"))
	platform.worker = worker
	var phases := ["success", "cancel", "unknown", "budget", "parameter", "shared", "optional"]
	var answers := PackedStringArray()
	var failures := 0
	for phase: String in phases:
		# A canceled export can leave a producer's own queue populated, so each round uses a fresh producer.
		_reset_sidecar()
		platform.phase = phase
		var okay := platform.export_project(presets[0], true, "user://stream148.bin") == OK \
			and sidecar.begins == 1 and sidecar.ends == 1
		answers.append("%s=%s" % [phase, okay])
		failures += int(not okay)
	if worker.has_method("legacy_continues"):
		_reset_sidecar()
		platform.phase = "legacy"
		var raw := platform.export_project(presets[0], true, "user://stream148.bin") == OK \
			and sidecar.begins == 1 and sidecar.ends == 1
		print("CSHARP_EDITOR_EXPORT_FILES_RAW unit_cannot_cancel=%s" % raw)
		failures += int(not raw)
	platform.worker = null
	var id := worker.get_instance_id()
	worker.free()
	var cleanup := not is_instance_id_valid(id)
	failures += int(not cleanup)
	_retire()
	print("CSHARP_EDITOR_EXPORT_FILES_STREAM %s cleanup=%s" % [" ".join(answers), cleanup])
	print("CSHARP_EDITOR_EXPORT_FILES_RESULT failures=%s" % failures)
	get_tree().quit(failures)


func _retire() -> void:
	if sidecar != null:
		remove_export_plugin(sidecar)
		sidecar = null
	if platform != null:
		remove_export_platform(platform)
		platform = null


func _exit_tree() -> void:
	_retire()
