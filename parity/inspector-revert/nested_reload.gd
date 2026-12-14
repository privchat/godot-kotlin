extends SceneTree


func _initialize() -> void:
	var scene: Node = load("res://derived.tscn").instantiate()
	var parent_path := "First/Anchor" if OS.get_environment("PARENT_REVISION") == "1" else "Second/Anchor"
	var paths := {".": "Unit/Third/Anchor", "Unit": parent_path, "Pinned": "Third/Anchor"}
	var passed := true
	for key in paths:
		var owner_node := scene.get_node(key)
		var value: Node = owner_node.get("body")
		var actual := str(owner_node.get_path_to(value)) if value else "none"
		var ok: bool = is_same(value, owner_node.get_node(paths[key])) and actual == paths[key]
		ok = ok and owner_node.call("kotlin_body") == "Anchor"
		print("INHERIT owner=", key, " path=", actual, " ok=", ok)
		passed = passed and ok
	scene.free()
	print("INHERIT_RESULT passed=", passed)
	quit(0 if passed else 1)
