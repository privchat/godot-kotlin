@tool
extends EditorPlugin

const SCRIPT_PATH := "@SCRIPT@"
const FALLBACK_PATH := "res://scripts/PriorityImporterFallback.cs"
const CASES := [
	["fractional_win", 2, 3, "challenger"],
	["fractional_lose", 2, 4, "incumbent"],
	["float32_max", 2, 5, "challenger"],
	["zero", 1, 6, "incumbent"],
	["negative", 1, 7, "incumbent"],
	["positive_overflow", 2, 8, "incumbent"],
	["negative_overflow", 1, 9, "challenger"],
	["nan", 1, 10, "challenger"],
	["positive_infinity", 2, 11, "incumbent"],
	["negative_infinity", 1, 12, "challenger"],
]

var incumbent: EditorImportPlugin
var challenger: EditorImportPlugin

func _enter_tree() -> void:
	check_priority.call_deferred()

func _exit_tree() -> void:
	unregister()

func unregister() -> void:
	if challenger != null:
		remove_import_plugin(challenger)
		challenger = null
	if incumbent != null:
		remove_import_plugin(incumbent)
		incumbent = null

func make_importer(script: Script, label: String, mode: int) -> EditorImportPlugin:
	var importer := EditorImportPlugin.new()
	importer.set_script(script)
	importer.call("configure_priority", label, mode)
	add_import_plugin(importer)
	return importer

func check_choice(filesystem: EditorFileSystem, label: String, expected: String) -> bool:
	var source := "res://inputs/%s.prioritydemo" % label
	var manifest := source + ".import"
	var fresh := not FileAccess.file_exists(source) and not FileAccess.file_exists(manifest)
	var output := FileAccess.open(source, FileAccess.WRITE)
	if output == null:
		return false
	output.store_string("payload/" + label)
	output.close()
	filesystem.scan()
	var deadline := Time.get_ticks_msec() + 5000
	while Time.get_ticks_msec() < deadline and (filesystem.is_scanning() or not FileAccess.file_exists(manifest)):
		await get_tree().process_frame

	var cfg := ConfigFile.new()
	var actual := ""
	var artifact := false
	if cfg.load(manifest) == OK:
		var importer: String = cfg.get_value("remap", "importer", "")
		var path: String = cfg.get_value("remap", "path", "")
		actual = importer.trim_prefix("priority.")
		if not path.is_empty() and FileAccess.file_exists(path):
			var saved := ResourceLoader.load(source, "Resource", ResourceLoader.CACHE_MODE_IGNORE)
			artifact = saved != null and saved.resource_name == actual + ":payload/" + label
	print("CSHARP_EDITOR_IMPORT_PRIORITY_CASE ", label, " actual=", actual, " expected=", expected,
		" fresh=", fresh, " artifact=", artifact)
	return fresh and artifact and actual == expected

func check_priority() -> void:
	var filesystem := EditorInterface.get_resource_filesystem()
	await get_tree().process_frame
	while filesystem.is_scanning():
		await get_tree().process_frame

	var script := load(SCRIPT_PATH) as Script
	var fallback := load(FALLBACK_PATH) as Script if SCRIPT_PATH.ends_with(".cs") else null
	incumbent = make_importer(script, "incumbent", 2)
	challenger = make_importer(script, "challenger", 3)
	var failures := 0
	for row in CASES:
		var mode: int = row[2]
		if mode == 8 and fallback != null:
			# The managed out-of-domain reference has no _GetPriority override.
			remove_import_plugin(challenger)
			challenger = make_importer(fallback, "challenger", mode)
		incumbent.call("configure_priority", "incumbent", row[1])
		challenger.call("configure_priority", "challenger", mode)
		if not await check_choice(filesystem, row[0], row[3]):
			failures += 1
	unregister()
	var quiet := 0
	var deadline := Time.get_ticks_msec() + 6000
	while quiet < 45 and Time.get_ticks_msec() < deadline:
		await get_tree().process_frame
		quiet = 0 if filesystem.is_scanning() else quiet + 1
	failures += int(quiet != 45)
	print("CSHARP_EDITOR_IMPORT_PRIORITY_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)
