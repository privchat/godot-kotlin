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


func _persisted(resource: Resource, outlines: Dictionary, tangents: Dictionary, format: String) -> bool:
	var path := "user://grouped-geometry-%d.%s" % [OS.get_process_id(), format]
	if ResourceSaver.save(resource, path) != OK:
		return false
	var copy := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var removed := DirAccess.remove_absolute(path) == OK
	return removed and copy != null \
		and _matches(copy.get("groupedOutlines"), outlines, TYPE_PACKED_VECTOR2_ARRAY) \
		and _matches(copy.get("groupedTangents"), tangents, TYPE_PACKED_VECTOR4_ARRAY)


func _baked_outline(group: Array) -> bool:
	var curve := Curve2D.new()
	if group.size() != 2:
		return false
	for point in group[1]:
		curve.add_point(point)
	return curve.point_count == 3 and absf(curve.get_baked_length() - 10) < 0.25 \
		and curve.get_point_position(2) == Vector2(3, 9)


func _baked_tangents(group: Array) -> bool:
	if group.size() != 2:
		return false
	var packed := PackedFloat32Array()
	for cell in group[1]:
		packed.append_array(PackedFloat32Array([cell.x, cell.y, cell.z, cell.w]))
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = PackedVector3Array([Vector3.ZERO, Vector3(2, 0, 0), Vector3(0, 2, 0)])
	arrays[Mesh.ARRAY_NORMAL] = PackedVector3Array([Vector3.BACK, Vector3.BACK, Vector3.BACK])
	arrays[Mesh.ARRAY_TANGENT] = packed
	var mesh := ImporterMesh.new()
	mesh.add_surface(Mesh.PRIMITIVE_TRIANGLES, arrays)
	var result := mesh.get_mesh()
	if result == null or result.get_surface_count() != 1:
		return false
	var actual: PackedFloat32Array = result.surface_get_arrays(0)[Mesh.ARRAY_TANGENT]
	var expected := PackedFloat32Array([1, 0, 0, 1, 0, 1, 0, -1, -1, 0, 0, 1])
	if actual.size() != expected.size():
		return false
	for i in range(actual.size()):
		if absf(actual[i] - expected[i]) >= 0.001:
			return false
	return true


func _refuses_invalid(resource: Resource, outlines: Dictionary, tangents: Dictionary) -> bool:
	resource.set("groupedOutlines", {"wrong": [PackedVector4Array()]})
	resource.set("groupedTangents", {"wrong": [PackedVector4Array([Vector4(INF, 0, 0, 1)])]})
	var many := []
	many.resize(257)
	many.fill(PackedVector4Array())
	resource.set("groupedTangents", {"too-many": many})
	return _matches(resource.get("groupedOutlines"), outlines, TYPE_PACKED_VECTOR2_ARRAY) \
		and _matches(resource.get("groupedTangents"), tangents, TYPE_PACKED_VECTOR4_ARRAY)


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
	var script := load("res://scripts/kotlin_grouped_geometry.kt") as Script
	var resource := script.new() as Resource if script and script.can_instantiate() else null
	if resource == null or not resource.has_method("echo_outlines") or not resource.has_method("echo_tangents"):
		print("GROUPED_GEOMETRY_RESULT failures=1")
		quit(1)
		return
	var outline := PackedVector2Array([Vector2.ZERO, Vector2(3, 4), Vector2(3, 9)])
	var tangent := PackedVector4Array([Vector4(1, 0, 0, 1), Vector4(0, 1, 0, -1), Vector4(-1, 0, 0, 1)])
	var outline_rows: Array[PackedVector2Array] = [PackedVector2Array(), outline]
	var no_outlines: Array[PackedVector2Array] = []
	var outlines: Dictionary[String, Array] = {"轮廓": outline_rows, "empty": no_outlines}
	var tangent_rows: Array[PackedVector4Array] = [PackedVector4Array(), tangent]
	var no_tangents: Array[PackedVector4Array] = []
	var tangents: Dictionary[String, Array] = {"切线": tangent_rows, "empty": no_tangents}
	var defaults := _matches(resource.get("groupedOutlines"), {}, TYPE_PACKED_VECTOR2_ARRAY) \
		and _matches(resource.get("groupedTangents"), {}, TYPE_PACKED_VECTOR4_ARRAY)
	var input_outlines := outlines.duplicate(true)
	var input_tangents := tangents.duplicate(true)
	var methods := _matches(resource.call("echo_outlines", input_outlines), outlines, TYPE_PACKED_VECTOR2_ARRAY) \
		and _matches(resource.call("echo_tangents", input_tangents), tangents, TYPE_PACKED_VECTOR4_ARRAY)
	resource.set("groupedOutlines", input_outlines)
	resource.set("groupedTangents", input_tangents)
	input_outlines["轮廓"][1] = PackedVector2Array()
	input_tangents["切线"][1] = PackedVector4Array()
	var stored_outlines: Variant = resource.get("groupedOutlines")
	var stored_tangents: Variant = resource.get("groupedTangents")
	var detached := _matches(stored_outlines, outlines, TYPE_PACKED_VECTOR2_ARRAY) \
		and _matches(stored_tangents, tangents, TYPE_PACKED_VECTOR4_ARRAY)
	var baked := detached and _baked_outline(stored_outlines["轮廓"]) and _baked_tangents(stored_tangents["切线"])
	var refused := true
	if not OS.get_cmdline_user_args().has("--shared"):
		refused = _refuses_invalid(resource, outlines, tangents)
		print("GROUPED_GEOMETRY_KOTLIN invalid_state_preserved=", refused)
	var text := _persisted(resource, outlines, tangents, "tres")
	var binary := _persisted(resource, outlines, tangents, "res")
	var resource_ref: WeakRef = weakref(resource)
	resource = null
	await _collect_wrappers()
	var released := resource_ref.get_ref() == null
	var passed := defaults and methods and detached and baked and refused and text and binary and released
	print("GROUPED_GEOMETRY_SHARED defaults=", defaults, " methods=", methods, " detached=", detached,
		" baked=", baked, " text=", text, " binary=", binary, " released=", released)
	print("GROUPED_GEOMETRY_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
