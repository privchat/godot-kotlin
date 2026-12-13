extends SceneTree

func _initialize() -> void:
	var passed := true
	for scene in ["invalid", "corrected"]:
		var holder: Node = load("res://" + scene + ".tscn").instantiate()
		var kt: bool = holder.get_script().is_class("KotlinScript")
		var expected := {"lives": -2147483648, "speed": 100, "count": 4294967296, "stance": 2}
		if scene == "invalid":
			expected.merge({"lives": 3 if kt else 0, "speed": 101, "stance": 1 if kt else 3}, true)
		for key in expected:
			var raw: Variant = holder.get(key)
			var field: String = holder.call("kotlin_" + key)
			var want: String = ["IDLE", "GUARD", "CHARGE", "3"][expected[key]] if key == "stance" else str(expected[key])
			var ok: bool = raw == expected[key] and field == want
			passed = passed and ok
			print("SCALAR_RELOAD scene=", scene, " key=", key, " value=", raw, " field=", field, " ok=", ok)
		holder.free()
	print("SCALAR_RELOAD_RESULT passed=", passed)
	quit(0 if passed else 1)
