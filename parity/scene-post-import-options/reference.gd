@tool
extends EditorScenePostImportPlugin

func _get_import_options(path: String) -> void:
	if not path.ends_with("post-valid.gltf"):
		return
	add_import_option_advanced(TYPE_INT, "rpost/layout", 0, PROPERTY_HINT_ENUM, "Basic,Wide")
	add_import_option_advanced(TYPE_BOOL, "rpost/enabled", true)

func _post_process(scene: Node) -> void:
	if scene.name != "PostValid":
		return
	scene.set_meta("schema_layout", get_option_value(&"rpost/layout"))
	scene.set_meta("schema_enabled", get_option_value(&"rpost/enabled"))
