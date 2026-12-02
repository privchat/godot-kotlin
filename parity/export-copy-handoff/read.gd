extends SceneTree

func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	var active := OS.get_environment("GODOT_EXPORT_COPY_EXPECT") == "active"
	var direct := load("res://customization/direct.tres") as Resource
	var declined := load("res://customization/declined.tres") as Resource
	var accepted_scene := load("res://customization/accepted.tscn") as PackedScene
	var declined_scene := load("res://customization/declined.tscn") as PackedScene
	if direct == null or declined == null or accepted_scene == null or declined_scene == null:
		quit(1)
		return
	var accepted := accepted_scene.instantiate()
	var kept := declined_scene.instantiate()
	var nested := accepted.get_meta(&"payload") as Resource
	var named: bool = direct.resource_name == ("ExportDirect" if active else "AuthorDirect") and declined.resource_name == "AuthorDeclined"
	var embedded: bool = nested != null and nested.resource_name == ("ExportNested" if active else "AuthorNested")
	var replaced: bool = accepted.name == (&"ExportRoot" if active else &"AuthorRoot") \
		and accepted.get_meta(&"state") == ("ExportScene" if active else "AuthorScene") \
		and accepted.get_child_count() == 1 and accepted.get_child(0).name == (&"ExportChild" if active else &"AuthorChild")
	var preserved: bool = kept.name == &"KeepRoot" and kept.get_child_count() == 1 and kept.get_child(0).name == &"KeepChild"
	accepted.free()
	kept.free()
	print("EXPORT_COPY_PACK resources=", named, " nested=", embedded, " scene=", replaced, " declined=", preserved)
	quit(0 if named and embedded and replaced and preserved else 1)
