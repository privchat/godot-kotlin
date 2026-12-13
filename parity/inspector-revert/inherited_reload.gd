extends SceneTree

func _initialize() -> void:
	var updated := OS.get_environment("PARENT_REVISION") == "2"
	var lives := 19 if updated else 12
	var stance := 0 if updated else 2
	var root_node: Node = load("res://derived.tscn").instantiate()
	var passed := true
	for node in [root_node, root_node.get_node("Unit")]:
		var values := {"lives": lives, "stance": stance, "speed": 41 if node == root_node else 42}
		for key in values:
			var raw: Variant = node.get(key)
			var field: String = node.call("kotlin_" + key)
			var expected: String = ["IDLE", "GUARD", "CHARGE"][stance] if key == "stance" else str(values[key])
			var ok: bool = raw == values[key] and field == expected
			print("INHERIT ", node.name, " ", key, " ", raw, " ", field, " ok=", ok)
			passed = passed and ok
	root_node.free()
	print("INHERIT_RESULT passed=", passed)
	quit(0 if passed else 1)
