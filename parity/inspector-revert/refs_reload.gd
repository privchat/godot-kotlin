extends SceneTree

func _initialize() -> void:
	var root_node: Node = load("res://derived.tscn").instantiate()
	var unit := root_node.get_node("Unit")
	var first := OS.get_environment("PARENT_REVISION") == "1"
	var values := {"icon": "32x16" if first else "48x16", "settings": "21" if first else "27"}
	if OS.get_environment("INSPECTOR_CASE") == "nodes":
		values["body"] = "First" if first else "Second"
	var passed: bool = unit.get("speed") == 42 and unit.get("lives") == 27
	for key in values:
		var ok: bool = root_node.get(key) == null and root_node.call("kotlin_" + key) == "none"
		var field: String = unit.call("kotlin_" + key)
		ok = ok and unit.get(key) != null and field == values[key]
		if key == "body":
			# The C# scene saver omits a cleared NodePath override. It is
			# resolved afresh per instance, unlike an explicit null Resource.
			var pinned := root_node.get_node("Pinned")
			ok = root_node.get(key) == root_node.get_node(values[key]) and root_node.call("kotlin_body") == values[key]
			ok = ok and unit.get(key) == unit.get_node(values[key]) and field == values[key]
			ok = ok and pinned.get(key) == pinned.get_node("Third") and pinned.call("kotlin_body") == "Third"
			print("NODE_PATH root=", root_node.call("kotlin_body"), " pinned=", pinned.call("kotlin_body"), " ok=", ok)
		print("INHERIT ", key, " cleared=", root_node.get(key) == null, " sibling=", field, " ok=", ok)
		passed = passed and ok
	root_node.free()
	print("INHERIT_RESULT passed=", passed)
	quit(0 if passed else 1)
