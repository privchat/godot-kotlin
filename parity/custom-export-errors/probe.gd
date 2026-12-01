@tool
extends EditorPlugin

const COUNT := 5

func _enter_tree() -> void:
	call_deferred("_probe")


func _export_results(platform: EditorExportPlatform, preset: EditorExportPreset, base: String) -> Array:
	return [
		platform.export_project(preset, true, "res://probe-full.pck"),
		platform.export_pack(preset, true, "res://probe-pack.pck"),
		platform.export_zip(preset, false, "res://probe-zip.zip"),
		platform.export_pack_patch(preset, true, "res://probe-pack-patch.pck", PackedStringArray([base])),
		platform.export_zip_patch(preset, false, "res://probe-zip-patch.zip", PackedStringArray([base])),
	]


func _probe() -> void:
	var csharp := "--csharp" in OS.get_cmdline_user_args()
	var filename := "res://scripts/PortableDataExportReference.cs" if csharp else "res://scripts/kotlin_custom_export_platform.kt"
	var implementation := load(filename) as Script
	var platform := EditorExportPlatformExtension.new()
	platform.set_script(implementation)
	if not platform.has_method("kotlin_configure_export_probe_error"):
		get_tree().quit(2)
		return

	var platform_id := platform.get_instance_id()
	add_export_platform(platform)
	var preset := platform.create_preset()
	var logo := platform.call("_get_logo") as Texture2D
	var ready := platform.get_os_name() == "KotlinPack" and logo != null and logo.get_size() == Vector2(2, 2)
	var logo_id := logo.get_instance_id() if logo != null else 0
	logo = null
	var base := OS.get_environment("GODOT_KOTLIN_EXPORT_ERROR_BASE")
	var packer := PCKPacker.new()
	var packed := (
		packer.pck_start(base) == OK
		and packer.add_file("res://payload.gd", "res://payload.gd") == OK
		and packer.flush() == OK
	)
	var base_sha := FileAccess.get_sha256(base)
	var valid := packed and base_sha.length() == 64
	for value in [OK, ERR_UNAUTHORIZED, ERR_PRINTER_ON_FIRE]:
		platform.call("kotlin_configure_export_probe_error", value)
		var expected := []
		expected.resize(COUNT)
		expected.fill(value)
		valid = _export_results(platform, preset, base) == expected and valid

	var expected_failure := []
	expected_failure.resize(COUNT)
	expected_failure.fill(FAILED)
	var invalid := []
	if not csharp:
		for value in [4294967296, -4294967296, 4294967300, -4294967292, -1, 49]:
			platform.call("kotlin_configure_export_probe_error", value)
			invalid.append(_export_results(platform, preset, base))
	var refused := csharp or (invalid.size() == 6 and invalid.all(func(row: Array) -> bool: return row == expected_failure))
	platform.call("kotlin_configure_export_probe_error", OK)
	var recovered := _export_results(platform, preset, base) == [OK, OK, OK, OK, OK]
	var output_paths := ["probe-full.pck", "probe-pack.pck", "probe-zip.zip", "probe-pack-patch.pck", "probe-zip-patch.zip"]
	var preserved := FileAccess.get_sha256(base) == base_sha
	for path in output_paths:
		preserved = preserved and not FileAccess.file_exists("res://" + path)
	preset = null
	remove_export_platform(platform)
	platform = null
	if csharp:
		var helper := Node.new()
		helper.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _frame in range(3):
			helper.call("CollectWrappers")
			await get_tree().process_frame
		helper.free()
	for _frame in range(30):
		await get_tree().process_frame
	print("CUSTOM_EXPORT_ERRORS_SHARED ready=", ready, " valid=", valid, " recovered=", recovered,
		" preserved=", preserved)
	print("CUSTOM_EXPORT_ERRORS_EDITOR_REFS platform=", is_instance_id_valid(platform_id),
		" logo=", is_instance_id_valid(logo_id))
	print("CUSTOM_EXPORT_ERRORS_INVALID ", invalid)
	var passed := ready and valid and refused and recovered and preserved
	print("CUSTOM_EXPORT_ERRORS_RESULT failures=", 0 if passed else 1)
	get_tree().quit(0 if passed else 1)
