@tool
extends EditorPlugin

const CLASS_FILE := "res://profile_class_witness.kres"
const IMPORT_FILE := "res://profile_import_witness.kimp"
const DEPENDENCY := "res://profile_dependency.tres"
const CACHE := "res://.godot/editor/used_class_cache"

func _enter_tree() -> void:
	_run.call_deferred()

func _fail(reason: String) -> void:
	print("PROFILE_PROBE failure=", reason)
	get_tree().quit(1)

func _run() -> void:
	var loader := ClassDB.instantiate("ResourceFormatLoader") as ResourceFormatLoader
	var importer := ClassDB.instantiate("EditorImportPlugin") as EditorImportPlugin
	if not loader or not importer:
		_fail("instantiate")
		return
	loader.set_script(load("res://scripts/kotlin_resource_loader.kt"))
	importer.set_script(load("res://scripts/kotlin_import_plugin.kt"))
	if not loader.get_script() or not importer.get_script():
		_fail("attach Kotlin")
		return
	var loader_ref := weakref(loader)
	var importer_ref := weakref(importer)
	add_import_plugin(importer, true)
	var fs := EditorInterface.get_resource_filesystem()
	for _i in range(400):
		if not fs.is_scanning():
			break
		await get_tree().create_timer(0.025).timeout
	if not _write_fixture(CLASS_FILE, "profile sample") or not _write_fixture(IMPORT_FILE, "import sample"):
		_fail("write source fixtures")
		return
	if ResourceSaver.save(Gradient.new(), DEPENDENCY) != OK:
		_fail("save dependency")
		return
	fs.scan()
	for _i in range(400):
		if not fs.is_scanning() and FileAccess.file_exists(IMPORT_FILE + ".import"):
			break
		await get_tree().create_timer(0.025).timeout
	var imported := FileAccess.file_exists(IMPORT_FILE + ".import")
	# Register on the editor thread after the initial filesystem scan and import.
	ResourceLoader.add_resource_format_loader(loader, true)
	fs.update_file(CLASS_FILE)
	if fs.get_file_type(CLASS_FILE) != "Resource":
		_fail("resource recognized")
		return
	var detect: Button
	for button in EditorInterface.get_base_control().find_children("*", "Button", true, false):
		if button.text == "Detect from Project":
			detect = button
			break
	if not imported or not detect:
		_fail("import or detect button, imported=%s button=%s" % [imported, is_instance_valid(detect)])
		return
	# Route through the engine's project-detection action and confirmation.
	detect.pressed.emit()
	await get_tree().process_frame
	var confirmation: ConfirmationDialog
	for dialog in detect.get_window().find_children("*", "ConfirmationDialog", true, false):
		if dialog.dialog_text.begins_with("This will scan"):
			confirmation = dialog
			break
	if not confirmation:
		_fail("confirmation")
		return
	confirmation.confirmed.emit()
	confirmation.hide()
	await get_tree().process_frame
	var classes := PackedStringArray()
	var dependencies := PackedStringArray()
	for line in FileAccess.get_file_as_string(CACHE).split("\n", false):
		var parts := line.split("::", true)
		if parts.size() >= 5 and parts[0] == CLASS_FILE:
			classes = parts[3].split(",", false)
		if parts.size() >= 5 and parts[0] == IMPORT_FILE:
			dependencies = parts[4].split(",", false)
	ResourceLoader.remove_resource_format_loader(loader)
	remove_import_plugin(importer)
	loader = null
	importer = null
	# The official .NET fixtures release their RefCounted wrappers through managed finalization.
	if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
		var lifetime := Node.new()
		lifetime.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		lifetime.call("CollectWrappers")
		lifetime.free()
	await get_tree().process_frame
	await get_tree().process_frame
	classes.sort()
	var released := loader_ref.get_ref() == null and importer_ref.get_ref() == null
	print("PROFILE_PROBE imported=", imported, " classes=", classes, " dependencies=", dependencies, " released=", released)
	var passed := classes == PackedStringArray(["Curve", "Gradient"]) and dependencies == PackedStringArray([DEPENDENCY]) and released
	get_tree().quit(0 if passed else 1)

func _write_fixture(path: String, contents: String) -> bool:
	var file := FileAccess.open(path, FileAccess.WRITE)
	if file == null:
		return false
	file.store_string(contents)
	return true
