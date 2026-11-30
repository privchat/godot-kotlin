extends SceneTree


func _initialize() -> void:
	_probe.call_deferred()


func _matches(value: Variant, expected: Dictionary, element_type: int) -> bool:
	if not value is Dictionary or value.get_typed_key_builtin() != TYPE_STRING \
			or value.get_typed_value_builtin() != TYPE_ARRAY or value.size() != expected.size():
		return false
	for key in expected:
		var rows: Variant = value.get(key)
		if not rows is Array or rows.get_typed_builtin() != element_type or rows != expected[key]:
			return false
	return true


func _persisted(resource: Resource, routes: Dictionary, indices: Dictionary, format: String) -> bool:
	var path := "user://grouped-integer-rows-%d.%s" % [OS.get_process_id(), format]
	if ResourceSaver.save(resource, path) != OK:
		return false
	var copy := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var removed := DirAccess.remove_absolute(path) == OK
	return removed and copy != null \
		and _matches(copy.get("namedRoutes"), routes, TYPE_PACKED_INT64_ARRAY) \
		and _matches(copy.get("namedIndices"), indices, TYPE_PACKED_INT32_ARRAY)


func _refuses_invalid(resource: Resource, routes: Dictionary, indices: Dictionary) -> bool:
	var rows := []
	rows.resize(257)
	rows.fill(PackedInt64Array())
	for invalid in [{"bad": rows}, {"bad": [PackedInt32Array()]}, {"bad": [null]}]:
		resource.set("namedRoutes", invalid)
		if not _matches(resource.get("namedRoutes"), routes, TYPE_PACKED_INT64_ARRAY):
			return false
	var oversized := PackedInt32Array()
	oversized.resize(4097)
	resource.set("namedIndices", {"bad": [oversized]})
	return _matches(resource.get("namedIndices"), indices, TYPE_PACKED_INT32_ARRAY)


func _collect_wrappers() -> void:
	var source := "res://scripts/BuildProfileLifetime.cs"
	if ResourceLoader.exists(source):
		var helper := Node.new()
		helper.set_script(load(source))
		for _frame in range(3):
			helper.call("CollectWrappers")
			await process_frame
		helper.free()
	await process_frame


func _probe() -> void:
	var script := load("res://scripts/kotlin_grouped_integer_rows.kt") as Script
	var resource := script.new() as Resource if script and script.can_instantiate() else null
	if resource == null:
		print("GROUPED_INTEGER_ROWS_RESULT failures=1")
		quit(1)
		return
	const FIRST := 9007199254740992
	const SECOND := 9007199254740993
	const END := 9223372036854775807
	var route := PackedInt64Array([FIRST, SECOND, END])
	var triangles := PackedInt32Array([0, 1, 2, 0, 2, 3])
	var route_rows: Array[PackedInt64Array] = [PackedInt64Array(), route]
	var index_rows: Array[PackedInt32Array] = [PackedInt32Array([0, 1, 8]), triangles]
	var limits64: Array[PackedInt64Array] = [PackedInt64Array([-9223372036854775807 - 1, END])]
	var limits32: Array[PackedInt32Array] = [PackedInt32Array([-2147483648, 2147483647])]
	var routes: Dictionary[String, Array] = {"路线": route_rows, "limits": limits64}
	var indices: Dictionary[String, Array] = {"三角": index_rows, "limits": limits32}
	var defaults := _matches(resource.get("namedRoutes"), {}, TYPE_PACKED_INT64_ARRAY) \
		and _matches(resource.get("namedIndices"), {}, TYPE_PACKED_INT32_ARRAY)
	var input_routes := routes.duplicate(true)
	var input_indices := indices.duplicate(true)
	var methods := _matches(resource.call("echo_routes", input_routes), routes, TYPE_PACKED_INT64_ARRAY) \
		and _matches(resource.call("echo_indices", input_indices), indices, TYPE_PACKED_INT32_ARRAY)
	resource.set("namedRoutes", input_routes)
	resource.set("namedIndices", input_indices)
	input_routes["路线"][1] = PackedInt64Array()
	input_indices["三角"][1] = PackedInt32Array()
	var detached := _matches(resource.get("namedRoutes"), routes, TYPE_PACKED_INT64_ARRAY) \
		and _matches(resource.get("namedIndices"), indices, TYPE_PACKED_INT32_ARRAY)
	var astar := AStar2D.new()
	for index in range(route.size()):
		astar.add_point(route[index], Vector2(index, 0))
	var routed: bool = resource.call("connect_route", astar, "路线", 1) == true \
		and astar.get_id_path(FIRST, END) == route and astar.get_id_path(END, FIRST).is_empty()
	var mesh := ArrayMesh.new()
	var meshed: bool = resource.call("apply_indices", mesh, "三角", 1) == true and mesh.get_surface_count() == 1 \
		and mesh.surface_get_arrays(0)[Mesh.ARRAY_INDEX] == triangles
	var refused: bool = resource.call("connect_route", astar, "路线", 0) == false \
		and resource.call("connect_route", astar, "limits", 0) == false \
		and resource.call("apply_indices", mesh, "三角", 0) == false \
		and resource.call("apply_indices", mesh, "missing", -1) == false \
		and mesh.get_surface_count() == 1 and astar.get_id_path(FIRST, END) == route
	var text := _persisted(resource, routes, indices, "tres")
	var binary := _persisted(resource, routes, indices, "res")
	var valid_rejections := true
	if not OS.get_cmdline_user_args().has("--shared"):
		valid_rejections = _refuses_invalid(resource, routes, indices)
		print("GROUPED_INTEGER_ROWS_KOTLIN invalid_state_preserved=", valid_rejections)
	var resource_ref: WeakRef = weakref(resource)
	var mesh_ref: WeakRef = weakref(mesh)
	resource = null
	mesh = null
	await _collect_wrappers()
	var released := resource_ref.get_ref() == null and mesh_ref.get_ref() == null
	var passed := defaults and methods and detached and routed and meshed and refused and text and binary and released and valid_rejections
	print("GROUPED_INTEGER_ROWS_SHARED defaults=", defaults, " methods=", methods, " detached=", detached,
		" routed=", routed, " meshed=", meshed, " refused=", refused, " text=", text, " binary=", binary, " released=", released)
	print("GROUPED_INTEGER_ROWS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
