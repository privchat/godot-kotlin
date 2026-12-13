extends SceneTree

func _initialize() -> void:
	var root_node: Node = load("res://derived.tscn").instantiate()
	var values := {"lives": 0, "count": 0, "ratio": 0.0, "pace": 0.0, "armed": false,
		"speed": 0, "stance": 0, "label": "", "tag": &""}
	var passed := true
	for key in values:
		var value: Variant = root_node.get(key)
		var ok := is_same(value, values[key])
		print("INHERIT ", key, " ", var_to_str(value), " field=", root_node.call("kotlin_" + key), " ok=", ok)
		passed = passed and ok
	var unit := root_node.get_node("Unit")
	passed = passed and unit.get("speed") == 42 and unit.get("lives") == 27
	root_node.free()
	print("INHERIT_RESULT passed=", passed)
	quit(0 if passed else 1)
