@tool
extends EditorPlugin


func _enter_tree() -> void:
	_probe.call_deferred()


func _refresh(editor: Control) -> void:
	for dialog: EditorFileDialog in editor.find_children("*", "EditorFileDialog", true, false):
		if dialog.title == "Export Scene to glTF 2.0 File":
			dialog.file_selected.emit(ProjectSettings.globalize_path("res://witness.glb"))
			break
	await get_tree().process_frame


func _property_path(settings: Object) -> String:
	for item: Dictionary in settings.get_property_list():
		if String(item.name).ends_with("/parity_strength") and item.type == TYPE_INT and item.hint == PROPERTY_HINT_RANGE and item.hint_string == "0,10,1":
			return item.name
	return ""


func _probe() -> void:
	EditorInterface.open_scene_from_path("res://root.tscn")
	for _i in range(120):
		if EditorInterface.get_edited_scene_root() != null:
			break
		await get_tree().process_frame
	var extension := GLTFDocumentExtension.new()
	extension.resource_name = "ParityExportSettings"
	extension.set_script(load("@SCRIPT@"))
	GLTFDocument.register_gltf_document_extension(extension, true)
	var editor := EditorInterface.get_base_control()
	await _refresh(editor)
	var settings: Object
	for inspector: EditorInspector in editor.find_children("*", "EditorInspector", true, false):
		var object := inspector.get_edited_object()
		if object != null and object.get_class() == "EditorSceneExporterGLTFSettings":
			settings = object
			break
	var path := _property_path(settings) if settings != null else ""
	var appeared: bool = not path.is_empty() and settings.get(path) == 7
	if appeared:
		settings.set(path, 9)
	var changed: bool = extension.get("parity_strength") == 9
	var valid_shape := true
	if extension.has_method("kotlin_set_invalid") and appeared:
		var properties: Array = extension.call("_export_get_property_list", EditorInterface.get_edited_scene_root())
		var typed := properties.get_typed_builtin() == TYPE_DICTIONARY and properties.size() == 1
		extension.call("kotlin_set_invalid", true)
		await _refresh(editor)
		var refused := _property_path(settings).is_empty()
		extension.call("kotlin_set_invalid", false)
		await _refresh(editor)
		valid_shape = typed and refused and _property_path(settings) == path
		print("CSHARP_GLTF_EXPORT_SETTINGS_KOTLIN typed=", typed, " refused=", refused, " recovered=", valid_shape)
	GLTFDocument.unregister_gltf_document_extension(extension)
	# The exporter keeps the last resource per prefix. Replace the retained script before quitting.
	var replacement := GLTFDocumentExtension.new()
	replacement.resource_name = extension.resource_name
	GLTFDocument.register_gltf_document_extension(replacement, true)
	await _refresh(editor)
	GLTFDocument.unregister_gltf_document_extension(replacement)
	var removed := settings != null and not path.is_empty() and _property_path(settings).is_empty()
	extension.set_script(null)
	extension = null
	replacement = null
	var helper := "res://scripts/BuildProfileLifetime.cs"
	if ResourceLoader.exists(helper):
		var lifetime := Node.new()
		lifetime.set_script(load(helper))
		for _i in range(3):
			lifetime.call("CollectWrappers")
			await get_tree().process_frame
		lifetime.free()
	for window: ConfirmationDialog in editor.find_children("*", "ConfirmationDialog", true, false):
		if window.title == "Export Settings":
			window.hide()
	for _i in range(10):
		await get_tree().process_frame
	print("CSHARP_GLTF_EXPORT_SETTINGS settings=", settings != null, " appeared=", appeared, " changed=", changed, " removed=", removed)
	get_tree().quit(0 if appeared and changed and removed and valid_shape else 1)
