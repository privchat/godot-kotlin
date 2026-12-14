extends SceneTree

func _initialize() -> void:
	var root_node: Node = load("res://derived.tscn").instantiate()
	var unit := root_node.get_node("Unit")
	var first := OS.get_environment("PARENT_REVISION") == "1"
	var values := {"icon": "32x16" if first else "48x16", "settings": "21" if first else "27"}
	var passed: bool = unit.get("speed") == 42 and unit.get("lives") == 27
	for key in values:
		var ok: bool = root_node.get(key) == null and root_node.call("kotlin_" + key) == "none"
		var field: String = unit.call("kotlin_" + key)
		ok = ok and unit.get(key) != null and field == values[key]
		print("INHERIT ", key, " cleared=", root_node.get(key) == null, " sibling=", field, " ok=", ok)
		passed = passed and ok
	root_node.free()
	print("INHERIT_RESULT passed=", passed)
	quit(0 if passed else 1)
