extends SceneTree

func _initialize() -> void:
	var root_node: Node = load("res://derived.tscn").instantiate()
	var values := {"loadError": 0, "imageFlags": 0}
	var passed := true
	var first := OS.get_environment("PARENT_REVISION") == "1"
	var inherited := {"loadError": 44 if first else 2, "imageFlags": 3 if first else 1}
	for key in values:
		var value: Variant = root_node.get(key)
		var ok := is_same(value, values[key]) and is_same(root_node.call("kotlin_" + key), value)
		ok = ok and root_node.get_node("Unit").get(key) == inherited[key]
		print("INHERIT ", key, " ", var_to_str(value), " field=", root_node.call("kotlin_" + key), " ok=", ok)
		passed = passed and ok
	var unit := root_node.get_node("Unit")
	passed = passed and unit.get("speed") == 42 and unit.get("lives") == 27
	root_node.free()
	print("INHERIT_RESULT passed=", passed)
	quit(0 if passed else 1)
