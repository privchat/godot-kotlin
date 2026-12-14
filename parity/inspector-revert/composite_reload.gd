extends SceneTree

func _initialize() -> void:
	var node: Node = load("res://derived.tscn").instantiate()
	var unit := node.get_node("Unit")
	var first := OS.get_environment("PARENT_REVISION") == "1"
	var inherited := {"directionMode": 1 if first else 2, "layoutBits": 3 if first else 8, "usageBits": 6 if first else 16}
	var passed := true
	for key in inherited:
		var expected: int = {"directionMode": 0, "layoutBits": 2, "usageBits": 4}[key]
		var ok: bool = node.get(key) == expected and node.call("kotlin_" + key) == expected
		ok = ok and unit.get(key) == inherited[key] and unit.call("kotlin_" + key) == inherited[key]
		print("INHERIT ", key, " value=", node.get(key), " parent=", unit.get(key), " ok=", ok)
		passed = passed and ok
	node.free()
	print("INHERIT_RESULT passed=", passed)
	quit(0 if passed else 1)
