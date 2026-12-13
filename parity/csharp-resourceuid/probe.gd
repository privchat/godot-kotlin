@tool
extends EditorPlugin

const PATH := "res://custom-uid.kres"
const FALLBACK_UID := 282353
const LARGE_UID := 9223372036854775807

func _enter_tree() -> void:
	_run.call_deferred()

func _run() -> void:
	var file := FileAccess.open(PATH, FileAccess.WRITE)
	if file == null:
		get_tree().quit(1)
		return
	file.store_string("uid fixture")
	file.close()
	var script := load("@SCRIPT@") as Script
	var primary := ResourceFormatLoader.new()
	var fallback := ResourceFormatLoader.new()
	primary.set_script(script)
	fallback.set_script(script)
	if not primary.has_method(&"kotlin_set_fixture_uid"):
		get_tree().quit(1)
		return
	fallback.call(&"kotlin_set_fixture_uid", FALLBACK_UID)
	ResourceLoader.add_resource_format_loader(fallback, true)
	ResourceLoader.add_resource_format_loader(primary, true)
	var checks := {
		"large": [LARGE_UID, LARGE_UID],
		"zero": [0, 0],
		"sentinel": [-1, FALLBACK_UID],
	}
	if OS.get_environment("GODOT_KOTLIN_UID_INVALID_PROBE") == "1":
		checks["negative"] = [-2, FALLBACK_UID]
		checks["minimum"] = [-9223372036854775807 - 1, FALLBACK_UID]
	var passed := true
	for name: String in checks:
		var values: Array = checks[name]
		primary.call(&"kotlin_set_fixture_uid", values[0])
		var observed := ResourceLoader.get_resource_uid(PATH)
		passed = passed and observed == values[1]
		print("CSHARP_RESOURCEUID case=", name, " observed=", observed, " expected=", values[1])
	ResourceLoader.remove_resource_format_loader(primary)
	var unregistered := ResourceLoader.get_resource_uid(PATH) == FALLBACK_UID
	ResourceLoader.remove_resource_format_loader(fallback)
	var absent := ResourceLoader.get_resource_uid(PATH) == ResourceUID.INVALID_ID
	primary = null
	fallback = null
	var filesystem := EditorInterface.get_resource_filesystem()
	var quiet_frames := 0
	var deadline := Time.get_ticks_msec() + 12000
	while quiet_frames < 120 and Time.get_ticks_msec() < deadline:
		await get_tree().process_frame
		quiet_frames = 0 if filesystem.is_scanning() else quiet_frames + 1
	print("CSHARP_RESOURCEUID_RESULT unregistered=", unregistered, " absent=", absent)
	get_tree().quit(0 if passed and unregistered and absent and quiet_frames == 120 else 1)
