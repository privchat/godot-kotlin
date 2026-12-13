extends SceneTree

const HOOKS := "@HOOKS@"

func _initialize() -> void:
	var updated := OS.get_environment("PARENT_REVISION") == "2"
	var lives := 19 if updated else 12
	if HOOKS == "both":
		lives = 17
	elif HOOKS == "predicate":
		lives = 0
	var stance := 0 if updated else 2
	var root_node: Node = load("res://derived.tscn").instantiate()
	var passed := true
	for node in [root_node, root_node.get_node("Unit")]:
		var values := {"lives": lives, "stance": stance, "speed": 41 if node == root_node else 42}
		if node.get_script().is_tool():
			var kt: bool = node.get_script().is_class("KotlinScript")
			for key in ["lives", "stance"]:
				var default_value: Variant = node.property_get_revert(key)
				var can: bool = node.property_can_revert(key)
				var wanted: Variant = (3 if key == "lives" else 1) if kt else null
				if HOOKS in ["getter", "both"] and key == "lives":
					wanted = 17
				var expected_can: bool = key == "lives" if HOOKS in ["both", "predicate"] else kt
				passed = passed and can == expected_can and default_value == wanted
				print("GAME_QUERY ", node.name, " ", key, " ", can, " ", default_value)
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
