@tool
extends EditorScenePostImportPlugin

const DEFAULT_MATH := {
	"offset": Vector2(0.25, -0.5),
	"extent": Vector2i(2, 3),
	"direction": Vector3(-1, 0.5, 0.25),
	"anchor": Vector3i(-2147483648, 0, 2147483647),
	"region": Rect2i(1, 2, 3, 4),
	"tint": Color.RED,
}

func _get_import_options(path: String) -> void:
	if not path.ends_with("post-valid.gltf"):
		return
	add_import_option_advanced(TYPE_INT, "rpost/layout", 0, PROPERTY_HINT_ENUM, "Basic,Wide")
	add_import_option_advanced(TYPE_BOOL, "rpost/enabled", true)
	for key in DEFAULT_MATH:
		add_import_option_advanced(typeof(DEFAULT_MATH[key]), "rpost/" + key, DEFAULT_MATH[key])

func _post_process(scene: Node) -> void:
	if scene.name != "PostValid":
		return
	scene.set_meta("schema_layout", get_option_value(&"rpost/layout"))
	scene.set_meta("schema_enabled", get_option_value(&"rpost/enabled"))
	for key in DEFAULT_MATH:
		scene.set_meta("schema_" + key, get_option_value(StringName("rpost/" + key)))
