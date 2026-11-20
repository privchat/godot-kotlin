extends SceneTree

func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	var resource := load("res://customization/payload.tres") as Resource
	var scene := load("res://customization/payload.tscn") as PackedScene
	if resource == null or scene == null:
		print("EXPORT_CUSTOMIZATION_FAIL missing exported payload")
		quit(1)
		return
	var node := scene.instantiate()
	var expected := OS.get_environment("GODOT_KOTLIN_CUSTOMIZATION_EXPECT")
	var name := "AuthorResource" if expected == "off" else "ExportResource-" + expected
	var scene_value := "AuthorScene" if expected == "off" else "ExportScene-" + expected
	var direct: bool = resource.resource_name == name
	var nested: Resource = node.get_meta(&"payload")
	var linked: bool = nested != null and nested.resource_name == name
	var scene_changed: bool = node.get_meta(&"customized") == scene_value
	node.free()
	print("EXPORT_CUSTOMIZATION_PAYLOAD mode=", expected, " direct=", direct,
		" linked=", linked, " scene=", scene_changed)
	quit(0 if direct and linked and scene_changed else 1)
