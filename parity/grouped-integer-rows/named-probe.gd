extends SceneTree

const BINARY := "res://scripts/kotlin_grouped_binary_chunks.kt"
const INTEGER := "res://scripts/kotlin_grouped_integer_rows.kt"
const ROUTE_START := 9007199254741003
const ROUTE_END := 9007199254741007


func _initialize() -> void:
	_probe.call_deferred()


func _is_shape(value: Variant, expected: Dictionary, packed: int) -> bool:
	if not value is Dictionary or value.get_typed_key_builtin() != TYPE_STRING_NAME \
			or value.get_typed_value_builtin() != TYPE_ARRAY or value != expected:
		return false
	for rows: Array in value.values():
		if rows.get_typed_builtin() != packed:
			return false
	return true


func _round_trips(resource: Resource, property: String, expected: Dictionary, packed: int) -> bool:
	for extension: String in ["tres", "res"]:
		var path := "user://named-rows-%s-%d.%s" % [property, OS.get_process_id(), extension]
		if ResourceSaver.save(resource, path) != OK:
			return false
		var restored := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
		var removed := DirAccess.remove_absolute(path) == OK
		if not removed or restored == null or not _is_shape(restored.get(property), expected, packed):
			return false
	return true


func _verify_property(resource: Resource, property: String, echo: String, expected: Dictionary, packed: int) -> bool:
	var default_ok := _is_shape(resource.get(property), {}, packed)
	var metadata := resource.get_property_list().any(func(info: Dictionary) -> bool:
		return info.name == property and info.type == TYPE_DICTIONARY \
			and (info.usage & PROPERTY_USAGE_STORAGE) != 0 and (info.usage & PROPERTY_USAGE_EDITOR) != 0)
	var input := expected.duplicate(true)
	var method: Variant = resource.call(echo, input)
	resource.set(property, input)
	input.clear()
	var read: Variant = resource.get(property)
	var detached := _is_shape(method, expected, packed) and _is_shape(read, expected, packed)
	if detached:
		var original_key: Variant = expected.keys()[0]
		read[original_key].clear()
		detached = _is_shape(resource.get(property), expected, packed)
	return default_ok and metadata and detached


func _limits(data: Resource, numbers: Resource, bytes: Dictionary, indices: Dictionary, routes: Dictionary) -> bool:
	var max_byte := PackedByteArray()
	max_byte.resize(32768)
	var max_index := PackedInt32Array()
	max_index.resize(4096)
	var max_route := PackedInt64Array()
	max_route.resize(4096)
	var bytes_rows: Array[PackedByteArray] = [max_byte, max_byte]
	var index_rows: Array[PackedInt32Array] = [max_index]
	var route_rows: Array[PackedInt64Array] = [max_route]
	var bytes_limit: Dictionary[StringName, Array] = {StringName("路".repeat(256)): bytes_rows}
	var index_limit: Dictionary[StringName, Array] = {&"limit": index_rows}
	var route_limit: Dictionary[StringName, Array] = {&"limit": route_rows}
	var at_limit := _is_shape(data.call("echo_name_groups", bytes_limit), bytes_limit, TYPE_PACKED_BYTE_ARRAY) \
		and _is_shape(numbers.call("echo_index_names", index_limit), index_limit, TYPE_PACKED_INT32_ARRAY) \
		and _is_shape(numbers.call("echo_route_names", route_limit), route_limit, TYPE_PACKED_INT64_ARRAY)
	var checks := [
		[data, "nameGroups", "echo_name_groups", bytes, TYPE_PACKED_BYTE_ARRAY,
			[{&"over": [max_byte, max_byte, PackedByteArray([0])]}, {"string": bytes_rows}, {&"kind": index_rows}]],
		[numbers, "indexNames", "echo_index_names", indices, TYPE_PACKED_INT32_ARRAY,
			[{&"over": [max_index, PackedInt32Array([0])]}, {"string": index_rows}, {&"kind": route_rows}]],
		[numbers, "routeNames", "echo_route_names", routes, TYPE_PACKED_INT64_ARRAY,
			[{&"over": [max_route, PackedInt64Array([0])]}, {"string": route_rows}, {&"kind": index_rows}]],
	]
	var refused := true
	var reset := true
	for shape: Array in checks:
		var resource: Resource = shape[0]
		for invalid: Dictionary in shape[5]:
			refused = resource.callv(shape[2], [invalid]) == null and refused
			resource.set(shape[1], invalid)
			refused = _is_shape(resource.get(shape[1]), shape[3], shape[4]) and refused
		reset = _is_shape(resource.property_get_revert(shape[1]), {}, shape[4]) and reset
		resource.set(shape[1], {})
		reset = _is_shape(resource.get(shape[1]), {}, shape[4]) and reset
	print("NAMED_INTEGRAL_GROUPS_KOTLIN at_limit=", at_limit, " refused=", refused, " reset=", reset)
	return at_limit and refused and reset


func _probe() -> void:
	var binary_script := load(BINARY) as Script
	var integer_script := load(INTEGER) as Script
	var data := binary_script.new() as Resource if binary_script and binary_script.can_instantiate() else null
	var numbers := integer_script.new() as Resource if integer_script and integer_script.can_instantiate() else null
	if data == null or numbers == null or not data.has_method("echo_name_groups") or not numbers.has_method("echo_route_names"):
		print("NAMED_INTEGRAL_GROUPS_RESULT failures=1")
		quit(1)
		return
	var bytes_rows: Array[PackedByteArray] = [PackedByteArray([0, 127, 128, 255]), PackedByteArray()]
	var mesh_rows: Array[PackedInt32Array] = [PackedInt32Array([0, 1, 2]), PackedInt32Array([-2147483648, 2147483647])]
	var route_rows: Array[PackedInt64Array] = [PackedInt64Array([ROUTE_START, ROUTE_END]),
		PackedInt64Array([-9223372036854775807 - 1, 9223372036854775807])]
	var empty: Array[PackedByteArray] = []
	var bytes: Dictionary[StringName, Array] = {&"缓冲": bytes_rows, &"Empty": empty, &"empty": bytes_rows}
	var indices: Dictionary[StringName, Array] = {&"网格": mesh_rows}
	var routes: Dictionary[StringName, Array] = {&"路径": route_rows}
	var typed := _verify_property(data, "nameGroups", "echo_name_groups", bytes, TYPE_PACKED_BYTE_ARRAY)
	typed = _verify_property(numbers, "indexNames", "echo_index_names", indices, TYPE_PACKED_INT32_ARRAY) and typed
	typed = _verify_property(numbers, "routeNames", "echo_route_names", routes, TYPE_PACKED_INT64_ARRAY) and typed
	var state := GLTFState.new()
	var gltf: bool = data.call("apply_name_group", state, &"缓冲") == true and state.buffers == bytes_rows \
		and data.call("apply_name_group", state, &"missing") == false and state.buffers == bytes_rows \
		and data.call("apply_name_group", state, &"Empty") == true and state.buffers.is_empty()
	var mesh := ArrayMesh.new()
	var meshed: bool = numbers.call("apply_index_name", mesh, &"网格", 0) == true and mesh.get_surface_count() == 1 \
		and mesh.surface_get_arrays(0)[Mesh.ARRAY_INDEX] == mesh_rows[0] \
		and numbers.call("apply_index_name", mesh, &"网格", 1) == false and mesh.get_surface_count() == 1
	var graph := AStar2D.new()
	graph.add_point(ROUTE_START, Vector2.ZERO)
	graph.add_point(ROUTE_END, Vector2.ONE)
	var routed: bool = numbers.call("connect_route_name", graph, &"路径", 0) == true \
		and graph.are_points_connected(ROUTE_START, ROUTE_END, false) \
		and not graph.are_points_connected(ROUTE_END, ROUTE_START, false) \
		and graph.get_id_path(ROUTE_START, ROUTE_END) == route_rows[0] \
		and numbers.call("connect_route_name", graph, &"路径", 1) == false
	var persisted := _round_trips(data, "nameGroups", bytes, TYPE_PACKED_BYTE_ARRAY) \
		and _round_trips(numbers, "indexNames", indices, TYPE_PACKED_INT32_ARRAY) \
		and _round_trips(numbers, "routeNames", routes, TYPE_PACKED_INT64_ARRAY)
	var limits := true if "--shared" in OS.get_cmdline_user_args() else _limits(data, numbers, bytes, indices, routes)
	var tracked := [weakref(data), weakref(numbers), weakref(state), weakref(mesh), weakref(graph)]
	data = null
	numbers = null
	state = null
	mesh = null
	graph = null
	if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
		var gc := Node.new()
		gc.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _frame in range(3):
			gc.call("CollectWrappers")
			await process_frame
		gc.free()
	await process_frame
	var released := tracked.all(func(ref: WeakRef) -> bool: return ref.get_ref() == null)
	print("NAMED_INTEGRAL_GROUPS_SHARED typed=", typed, " gltf=", gltf, " mesh=", meshed,
		" route=", routed, " persisted=", persisted, " released=", released)
	var passed := typed and gltf and meshed and routed and persisted and released and limits
	print("NAMED_INTEGRAL_GROUPS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
