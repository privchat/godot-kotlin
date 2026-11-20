extends SceneTree

func _initialize() -> void:
	var resource := load("res://customization/payload.tres") as Resource
	var scene := load("res://customization/payload.tscn") as PackedScene
	var node := scene.instantiate()
	var payload: Resource = node.get_meta(&"payload")
	var original: bool = (
		resource.resource_name == "AuthorResource" and payload.resource_name == "AuthorResource"
		and node.get_meta(&"customized") == "AuthorScene"
	)
	node.free()
	print("EXPORT_CUSTOMIZATION_SOURCE original=", original)
	quit(0 if original else 1)
