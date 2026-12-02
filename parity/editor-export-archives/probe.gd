@tool
extends EditorPlugin

const PREFIX = "CSHARP_EDITOR_EXPORT_ARCHIVES_"
const SPARSE_PREFIX = (1 << 31) + 15
const MAGIC = 0x43504447


class ArchivePlatform extends EditorExportPlatformExtension:
	var worker: Node
	var mode := ""
	var seen_patches := false

	func _get_name() -> String:
		return "Archive Result 149"

	func _get_os_name() -> String:
		return "macOS"

	func _get_platform_features() -> PackedStringArray:
		return ["archive"]

	func _get_preset_features(_preset: EditorExportPreset) -> PackedStringArray:
		return []

	func _get_export_options() -> Array[Dictionary]:
		return [{ "name": "archive/enabled", "type": TYPE_BOOL, "default_value": true }]

	func _save(preset: EditorExportPreset, debug: bool, path: String) -> Error:
		return worker.call("save_round", self, preset, path, mode) if debug else ERR_INVALID_PARAMETER

	func _export_project(preset: EditorExportPreset, debug: bool, path: String, _flags: int) -> Error:
		return _save(preset, debug, path)

	func _export_pack(preset: EditorExportPreset, debug: bool, path: String, _flags: int) -> Error:
		return _save(preset, debug, path)

	func _export_zip(preset: EditorExportPreset, debug: bool, path: String, _flags: int) -> Error:
		return _save(preset, debug, path)

	func _export_pack_patch(preset: EditorExportPreset, debug: bool, path: String, patches: PackedStringArray, _flags: int) -> Error:
		seen_patches = patches.size() == 1 and patches[0].ends_with("/base.pck")
		return _save(preset, debug, path)

	func _export_zip_patch(preset: EditorExportPreset, debug: bool, path: String, patches: PackedStringArray, _flags: int) -> Error:
		seen_patches = patches.size() == 1 and patches[0].ends_with("/base.pck")
		return _save(preset, debug, path)


class Sidecar extends EditorExportPlugin:
	var begins := 0
	var ends := 0
	var malformed := false

	func _get_name() -> String:
		return "Archive 149 sidecar"

	func _export_begin(_features: PackedStringArray, _debug: bool, _path: String, _flags: int) -> void:
		begins += 1
		add_shared_object("res://fixture/libalpha.dylib", PackedStringArray(["arm64", "tooling"]), "bin/r149")
		add_shared_object("res://fixture/libbeta.dylib", PackedStringArray(), "")
		if malformed:
			add_shared_object("", PackedStringArray(["invalid"]), "")

	func _export_end() -> void:
		ends += 1


var platform: ArchivePlatform
var sidecar: Sidecar


func _enter_tree() -> void:
	platform = ArchivePlatform.new()
	add_export_platform(platform)
	_run.call_deferred()


func _archive_path(name: String) -> String:
	return ProjectSettings.globalize_path("res://archives/" + name)


func _check(mode: String, preset: EditorExportPreset, path: String) -> bool:
	platform.mode = mode
	platform.seen_patches = false
	var before := sidecar.begins
	var result: Error
	match mode:
		"embedded":
			result = platform.export_project(preset, true, path)
		"zip":
			result = platform.export_zip(preset, true, path)
		"pack_patch":
			result = platform.export_pack_patch(preset, true, path, PackedStringArray([_archive_path("base.pck")]))
		"zip_patch":
			result = platform.export_zip_patch(preset, true, path, PackedStringArray([_archive_path("base.pck")]))
		_:
			result = platform.export_pack(preset, true, path)
	var scoped := sidecar.begins == before + 1 and sidecar.ends == before + 1
	if mode == "failed":
		return result == ERR_CANT_CREATE and scoped and not platform.worker.call("has_result") and not FileAccess.file_exists(path)
	if mode == "malformed":
		return result == ERR_INVALID_DATA and scoped and not platform.worker.call("has_result") and FileAccess.file_exists(path)
	if mode == "legacy":
		return result == OK and scoped
	if mode.ends_with("_patch") and not platform.seen_patches:
		return false
	return result == OK and scoped and platform.worker.call("has_result") and platform.worker.call("objects_match") \
		and platform.worker.call("has_embedded") == (mode == "embedded")


func _change() -> bool:
	var updated := FileAccess.open("res://fixture/changed.probe", FileAccess.WRITE)
	if updated == null:
		return false
	updated.store_string("r149-new")
	updated.close()
	return true


func _embedded(preset: EditorExportPreset, path: String) -> bool:
	var original := FileAccess.open(path, FileAccess.WRITE)
	if original == null:
		return false
	original.store_string("head")
	original.seek(SPARSE_PREFIX - 1)
	original.store_8(91)
	original.close()
	if not _check("embedded", preset, path):
		return false
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		return false
	var start: int = platform.worker.call("embedded_start")
	var length: int = platform.worker.call("embedded_size")
	if start != SPARSE_PREFIX or length <= 12 or file.get_length() != start + length or file.get_buffer(4).get_string_from_ascii() != "head":
		return false
	file.seek(start - 1)
	if file.get_8() != 91:
		return false
	file.seek_end(-12)
	var pack_length := file.get_64()
	if file.get_32() != MAGIC or pack_length <= 0 or pack_length > length - 12:
		return false
	var header := start + length - pack_length - 12
	file.seek(header)
	# The pinned exporter narrows its padding operand to native int at this offset.
	var unaligned := header == start and header % 8 != 0
	print(PREFIX + "WIDE start=%d header=%d unaligned=%s" % [start, header, unaligned])
	return unaligned and file.get_32() == MAGIC


func _run() -> void:
	for frame in range(15):
		await get_tree().process_frame
	var presets := platform.get_current_presets()
	if presets.size() != 1 or DirAccess.make_dir_absolute(_archive_path("")) != OK:
		print(PREFIX + "RESULT failures=1 setup=false")
		get_tree().quit(1)
		return
	var preset: EditorExportPreset = presets[0]
	var worker := Node.new()
	worker.set_script(load("@SCRIPT@"))
	platform.worker = worker
	sidecar = Sidecar.new()
	add_export_plugin(sidecar)
	var pack := _check("pack", preset, _archive_path("base.pck"))
	var zip := _check("zip", preset, _archive_path("full.zip"))
	var embedded := _embedded(preset, _archive_path("embedded.bin"))
	var legacy := true
	if worker.has_method("has_legacy"):
		legacy = _check("legacy", preset, _archive_path("legacy.pck"))
		print(PREFIX + "RAW tags_became_list=%s" % legacy)
	var changed := _change()
	var pack_patch := _check("pack_patch", preset, _archive_path("patch.pck"))
	var zip_patch := _check("zip_patch", preset, _archive_path("patch.zip"))
	var failed := _check("failed", preset, _archive_path("missing/fail.pck"))
	sidecar.malformed = true
	var malformed := _check("malformed", preset, _archive_path("malformed.pck"))
	remove_export_plugin(sidecar)
	sidecar = null
	platform.mode = "empty"
	var empty: bool = platform.export_zip(preset, true, _archive_path("empty.zip")) == OK \
		and worker.call("empty_objects") and not worker.call("has_embedded")
	var retained: bool = worker.call("retained_match")
	platform.worker = null
	var id := worker.get_instance_id()
	worker.free()
	var cleanup := not is_instance_id_valid(id)
	_retire()
	var flags := [pack, zip, embedded, changed, pack_patch, zip_patch, failed, malformed, empty, retained, cleanup]
	var failures := flags.count(false) + int(not legacy)
	print(PREFIX + "SAVED pack=%s zip=%s embedded=%s changed=%s pack_patch=%s zip_patch=%s failed=%s malformed=%s empty=%s retained=%s cleanup=%s" % flags)
	print(PREFIX + "RESULT failures=%s" % failures)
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
