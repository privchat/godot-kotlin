extends SceneTree

func _initialize() -> void:
	_probe.call_deferred()

func _typed(value: Variant) -> bool:
	return value is Dictionary and value.get_typed_key_builtin() == TYPE_STRING \
		and value.get_typed_value_builtin() == TYPE_PACKED_INT32_ARRAY

func _round_trip(resource: Resource, expected: Dictionary, extension: String) -> bool:
	var path := "user://named-mesh-indices-%d.%s" % [OS.get_process_id(), extension]
	if ResourceSaver.save(resource, path) != OK:
		return false
	var copy := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var removed := DirAccess.remove_absolute(path) == OK
	if not removed or copy == null:
		return false
	var stored: Variant = copy.get("namedIndices")
	return _typed(stored) and stored == expected

func _mesh_widths(resource: Resource, mesh: ArrayMesh, shared: bool) -> bool:
	var importer := ImporterMesh.new()
	importer.add_surface(Mesh.PRIMITIVE_TRIANGLES, mesh.surface_get_arrays(0))
	var data := MeshDataTool.new()
	var tool := SurfaceTool.new()
	var state: int = resource.call("edit_mesh", mesh, importer, data, tool)
	var refused := true
	if not shared:
		refused = resource.call("refuses_mesh_widths", mesh, importer, data, tool) == true
		print("MESH_WIDTHS_KOTLIN refused_without_mutation=", refused)
	print("MESH_WIDTHS_SHARED surface=", (state & 1) != 0, " importer=", (state & 2) != 0,
		" vertex=", (state & 4) != 0, " indexed=", (state & 8) != 0)
	return state == 15 and refused

func _probe() -> void:
	var script := load("res://scripts/kotlin_named_mesh_indices.kt") as Script
	var resource := script.new() as Resource if script and script.can_instantiate() else null
	if resource == null:
		print("NAMED_MESH_INDICES_RESULT failures=1")
		quit(1)
		return
	var indices := PackedInt32Array([0, 1, 2, 0, 2, 3])
	var expected: Dictionary[String, PackedInt32Array] = {
		"面🎮": indices,
		"signed": PackedInt32Array([-2147483648, 0, 2147483647]),
		"short": PackedInt32Array([0, 1]),
		"empty": PackedInt32Array(),
	}
	var initial: Variant = resource.get("namedIndices")
	var defaults: bool = _typed(initial) and initial.is_empty()
	var metadata := resource.get_property_list().any(func(info: Dictionary):
		return info.name == &"namedIndices" and info.type == TYPE_DICTIONARY and info.hint == PROPERTY_HINT_TYPE_STRING \
			and info.hint_string in ["%d:;%d:" % [TYPE_STRING, TYPE_PACKED_INT32_ARRAY],
				"%d/0:;%d/0:" % [TYPE_STRING, TYPE_PACKED_INT32_ARRAY]] \
			and (info.usage & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR))
	var input := expected.duplicate()
	var reflected: Variant = resource.call("echo_indices", input)
	var exact: bool = _typed(reflected) and reflected == expected
	resource.set("namedIndices", reflected)
	input["面🎮"] = PackedInt32Array()
	var detached: bool = reflected == expected and resource.get("namedIndices") == expected
	reflected["signed"] = PackedInt32Array([1])
	var copied: Variant = resource.get("namedIndices")
	copied["面🎮"] = PackedInt32Array()
	detached = detached and resource.get("namedIndices") == expected

	var target := ArrayMesh.new()
	var applied: bool = resource.call("apply_indices", target, "面🎮") == true
	var consumed := applied and target.get_surface_count() == 1
	var topology := false
	var selection_refused := false
	if consumed:
		var arrays := target.surface_get_arrays(0)
		var vertices := PackedVector3Array([Vector3.ZERO, Vector3(3, 0, 0), Vector3(3, 2, 0), Vector3(0, 2, 0)])
		var faces := PackedVector3Array([vertices[0], vertices[1], vertices[2], vertices[0], vertices[2], vertices[3]])
		consumed = arrays[Mesh.ARRAY_INDEX] == indices and arrays[Mesh.ARRAY_VERTEX] == vertices
		topology = target.surface_get_primitive_type(0) == Mesh.PRIMITIVE_TRIANGLES and target.get_faces() == faces
		selection_refused = resource.call("apply_indices", target, "missing") == false \
			and resource.call("apply_indices", target, "signed") == false \
			and resource.call("apply_indices", target, "short") == false \
			and resource.call("apply_indices", target, "empty") == false \
			and target.get_surface_count() == 1 and target.surface_get_arrays(0)[Mesh.ARRAY_INDEX] == indices
	var signed: bool = resource.get("namedIndices")["signed"] == PackedInt32Array([-2147483648, 0, 2147483647])
	var binary := _round_trip(resource, expected, "res")
	var text := _round_trip(resource, expected, "tres")
	var shared := "--shared" in OS.get_cmdline_user_args()
	var widths := consumed and _mesh_widths(resource, target, shared)
	var weak: WeakRef = weakref(target)
	target = null
	if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
		var gc := Node.new()
		gc.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _frame in range(3):
			gc.call("CollectWrappers")
			await process_frame
		gc.free()
	await process_frame
	var released := weak.get_ref() == null
	print("NAMED_MESH_INDICES_SHARED defaults=", defaults, " metadata=", metadata, " exact=", exact,
		" detached=", detached, " consumed=", consumed, " topology=", topology, " selection_refused=", selection_refused,
		" signed=", signed, " binary=", binary, " text=", text, " released=", released)
	var passed: bool = defaults and metadata and exact and detached and consumed and topology and selection_refused \
		and signed and binary and text and released and widths
	if not shared:
		passed = _limits(resource, expected) and passed
	print("NAMED_MESH_INDICES_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)

func _limits(resource: Resource, expected: Dictionary) -> bool:
	var full := PackedInt32Array()
	full.resize(16384)
	var last: Variant = resource.callv("echo_indices", [{"/".repeat(256): full}])
	var limits: bool = _typed(last) and last["/".repeat(256)] == full
	var too_many := {}
	for i in range(257):
		too_many[str(i)] = PackedInt32Array()
	var malformed := [
		{&"indices": full}, {"indices": PackedInt64Array([1])}, {"indices": [2]},
		{"indices": null}, {"bound": full, "extra": PackedInt32Array([1])}, too_many,
		{"🎮".repeat(257): PackedInt32Array()},
	]
	var refused := true
	for invalid: Dictionary in malformed:
		refused = resource.callv("echo_indices", [invalid]) == null and refused
		resource.set("namedIndices", invalid)
		refused = refused and resource.get("namedIndices") == expected
	var oversized_return_refused: bool = resource.call("oversized_indices") == null
	var reverted: Variant = resource.property_get_revert("namedIndices")
	var typed_revert: bool = _typed(reverted) and reverted.is_empty()
	resource.set("namedIndices", {})
	var stored: Variant = resource.get("namedIndices")
	var cleared: bool = _typed(stored) and stored.is_empty()
	print("NAMED_MESH_INDICES_KOTLIN limits=", limits, " refused=", refused, " oversized_return_refused=", oversized_return_refused,
		" reverted=", typed_revert, " cleared=", cleared)
	return limits and refused and oversized_return_refused and typed_revert and cleared
