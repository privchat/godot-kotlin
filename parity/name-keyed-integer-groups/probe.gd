extends SceneTree

const SOURCE := "res://scripts/kotlin_name_keyed_integer_groups.kt"
const START := 9007199254740993
const END := 9007199254740997


func _initialize() -> void:
	_probe.call_deferred()


func _matches(actual: Variant, expected: Dictionary, nullable: bool) -> bool:
	if not actual is Dictionary or actual != expected or actual.get_typed_key_builtin() != TYPE_STRING_NAME \
			or actual.get_typed_value_builtin() != TYPE_DICTIONARY:
		return false
	for group: Dictionary in actual.values():
		if group.get_typed_key_builtin() != TYPE_INT or group.get_typed_value_builtin() != (TYPE_NIL if nullable else TYPE_INT):
			return false
	return true


func _cases() -> Array:
	var result := []
	for key: String in ["long", "ulong"]:
		for value: String in ["Long", "ULong"]:
			for nullable: bool in [false, true]:
				var property := key + value + ("Optional" if nullable else "Required")
				var min_value: int = -9223372036854775807 - 1
				var max_value: int = 9223372036854775807
				var k: int = -1 if key == "ulong" else min_value
				var v: int = min_value if value == "ULong" else max_value
				var key_bits: int = START if property == "longLongRequired" else k
				var value_bits: int = END if property == "longLongRequired" else v
				var group: Dictionary = Dictionary({}, TYPE_INT, "", null, TYPE_NIL if nullable else TYPE_INT, "", null)
				group[key_bits] = value_bits
				group[0] = null if nullable else 0
				var wrapped: Dictionary[StringName, Dictionary] = {&"路线🚀": group}
				result.append([property, nullable, wrapped])
	return result


func _save_reload(resource: Resource, cases: Array, ext: String) -> bool:
	var path := "user://name-keyed-integer-groups-%d.%s" % [OS.get_process_id(), ext]
	if ResourceSaver.save(resource, path) != OK:
		return false
	var restored := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var removed := DirAccess.remove_absolute(path) == OK
	if restored == null or not removed:
		return false
	return cases.all(func(row: Array) -> bool: return _matches(restored.get(row[0]), row[2], row[1]))


func _route(resource: Resource) -> bool:
	var graph := AStar2D.new()
	graph.add_point(START, Vector2.ZERO)
	graph.add_point(END, Vector2.ONE)
	var port: Dictionary = resource.get("longLongRequired")[&"路线🚀"]
	graph.connect_points(START, port[START], false)
	return graph.get_id_path(START, END) == PackedInt64Array([START, END]) and not graph.are_points_connected(END, START, false)


func _probe() -> void:
	if not ResourceLoader.exists(SOURCE):
		print("NAME_KEYED_GROUPS_RESULT failures=1")
		quit(1)
		return
	var script := load(SOURCE) as Script
	var resource := script.new() as Resource if script and script.can_instantiate() else null
	if resource == null or not resource.has_method("echo_longLongRequired"):
		print("NAME_KEYED_GROUPS_RESULT failures=1")
		quit(1)
		return
	var shared := "--shared" in OS.get_cmdline_user_args()
	var cases := _cases()
	var exact := _matches(resource.get("longLongRequired"), {&"默认": {START: -START}}, false)
	var detached := true
	var refused := true
	for row: Array in cases:
		var field: String = row[0]
		var input: Dictionary = row[2].duplicate(true)
		var output: Variant = resource.call("echo_" + field, input)
		resource.set(field, input)
		input[&"路线🚀"].clear()
		var current: Variant = resource.get(field)
		exact = _matches(output, row[2], row[1]) and _matches(current, row[2], row[1]) and exact
		if current is Dictionary and current.has(&"路线🚀"):
			current[&"路线🚀"].clear()
		detached = _matches(resource.get(field), row[2], row[1]) and detached
		if not shared:
			for invalid: Dictionary in [{"wrong": {0: 2}}, {&"wrong": {0: true}}]:
				refused = resource.callv("echo_" + field, [invalid]) == null and refused
				resource.set(field, invalid)
				refused = _matches(resource.get(field), row[2], row[1]) and refused
	var route := exact and _route(resource)
	var persisted := _save_reload(resource, cases, "tres") and _save_reload(resource, cases, "res")
	var weak: WeakRef = weakref(resource)
	resource = null
	if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
		var gc := Node.new()
		gc.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _frame in range(3):
			gc.call("CollectWrappers")
			await process_frame
		gc.free()
	await process_frame
	var released := weak.get_ref() == null
	if not shared:
		print("NAME_KEYED_GROUPS_KOTLIN wrong_key_or_cell_refused=", refused)
	print("NAME_KEYED_GROUPS_SHARED cases=", cases.size(), " exact=", exact, " detached=", detached,
		" route=", route, " persisted=", persisted, " released=", released)
	var passed := exact and detached and route and persisted and released and refused
	print("NAME_KEYED_GROUPS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
