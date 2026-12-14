extends SceneTree

# Read the untouched script instance, not the saved derived scene.
func _initialize() -> void:
	var node: Node = load("res://scalars.tscn").instantiate()
	var edited := @EDITED@
	var defaults := @DEFAULT@
	var kotlin: bool = node.get_script().resource_path.ends_with(".kt")
	var passed := true
	for key in edited:
		var initial: Variant = node.get(key)
		var answer: Variant = node.property_get_revert(key)
		var allowed := node.property_can_revert(key)
		node.set(key, null)
		var actual: Variant = node.get(key)
		var expected: Variant = edited[key] if kotlin else defaults[key]
		var valid := allowed and is_same(initial, edited[key]) and is_same(expected, actual)
		valid = valid and is_same(actual, node.call("kotlin_" + key)) and is_same(answer, edited[key] if kotlin else null)
		print("MATH_RUNTIME key=", key, " initial=", var_to_str(initial), " can=", allowed,
			" query=", var_to_str(answer), " after_nil=", var_to_str(actual), " ok=", valid)
		passed = passed and valid
	node.free()
	print("MATH_RUNTIME_RESULT passed=", passed)
	quit(0 if passed else 1)
