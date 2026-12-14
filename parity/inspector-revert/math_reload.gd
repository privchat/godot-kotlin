extends SceneTree

func _initialize() -> void:
	var root_node: Node = load("res://derived.tscn").instantiate()
	var values := @DEFAULT@
	var passed := true
	for key in values:
		var value: Variant = root_node.get(key)
		var ok := is_same(value, values[key]) and is_same(root_node.call("kotlin_" + key), value)
		print("INHERIT ", key, " ", var_to_str(value), " field=", root_node.call("kotlin_" + key), " ok=", ok)
		passed = passed and ok
	var unit := root_node.get_node("Unit")
	passed = passed and unit.get("speed") == 42 and unit.get("lives") == 27
	root_node.free()
	print("INHERIT_RESULT passed=", passed)
	quit(0 if passed else 1)
