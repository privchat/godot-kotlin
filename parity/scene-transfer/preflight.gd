extends SceneTree
# Inspect explicitly serialized values of a trusted scene before instantiate().
# Every configured field must have a serialized override.
func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() != 2:
		printerr("Expected SCENE RULES.json")
		quit(2)
		return
	var rules = JSON.parse_string(FileAccess.get_file_as_string(args[1]))
	if not _valid(rules):
		printerr("Invalid scene transfer rules")
		quit(2)
		return
	var scene := ResourceLoader.load(args[0], "PackedScene", ResourceLoader.CACHE_MODE_IGNORE) as PackedScene
	if scene == null:
		quit(2)
		return
	var hits := {}
	var errors := PackedStringArray()
	_visit(scene.get_state(), ".", rules, hits, errors, {})
	for path in rules:
		if not hits.has(path):
			errors.append(path + " missing_node")
			continue
		for key in rules[path]:
			if not hits[path].has(key):
				errors.append(path + "." + key + " missing_override")
	errors.sort()
	for message in errors:
		print("PREFLIGHT_FAIL ", message)
	print("PREFLIGHT_RESULT nodes=", hits.size(), " failures=", errors.size())
	quit(0 if errors.is_empty() else 1)

# A root instance is the inherited base. Visit it once, before the derived
# overrides. A reused PackedScene is independent at each sibling path.
func _visit(state: SceneState, prefix: String, rules: Dictionary, hits: Dictionary,
		errors: PackedStringArray, active: Dictionary) -> void:
	if active.has(state) or active.size() >= 128:
		errors.append(prefix + " recursive_or_too_deep")
		return
	active[state] = true
	for i in state.get_node_count():
		var local := str(state.get_node_path(i)).trim_prefix("./")
		var path := prefix if local == "." else (local if prefix == "." else prefix.path_join(local))
		if state.is_node_instance_placeholder(i):
			errors.append(path + " unresolved_placeholder")
			continue
		var child := state.get_node_instance(i)
		if child != null:
			_visit(child.get_state(), path, rules, hits, errors, active)
		if not rules.has(path):
			continue
		if not hits.has(path):
			hits[path] = {}
		for j in state.get_node_property_count(i):
			var key := str(state.get_node_property_name(i, j))
			if rules[path].has(key):
				hits[path][key] = true
				# Invalid base writes can reach a setter even if later overwritten.
				_check(path + "." + key, state.get_node_property_value(i, j), rules[path][key], errors)
	active.erase(state)

func _valid(rules: Variant) -> bool:
	if not rules is Dictionary or rules.is_empty():
		return false
	for path in rules:
		if path.is_empty() or not rules[path] is Dictionary or rules[path].is_empty():
			return false
		for key in rules[path]:
			if key.is_empty():
				return false
			var rule = rules[path][key]
			if rule is String and rule in ["int32", "nonnull_slots"]:
				continue
			if not rule is Array or rule.is_empty():
				return false
			for value in rule:
				if typeof(value) not in [TYPE_INT, TYPE_FLOAT] or value < -2147483648 or value > 2147483647 or int(value) != value:
					return false
	return true

func _check(path: String, value: Variant, rule: Variant, errors: PackedStringArray) -> void:
	if rule is Array:
		if not value is int or not rule.has(float(value)):
			errors.append(path + " enum")
	elif rule == "int32":
		if not value is int or value < -2147483648 or value > 2147483647:
			errors.append(path + " int32")
	elif not value is Array:
		errors.append(path + " expected_array")
	else:
		for i in value.size():
			if value[i] == null:
				errors.append("%s[%d] null" % [path, i])
