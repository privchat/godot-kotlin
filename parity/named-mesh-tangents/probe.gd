extends SceneTree

func _initialize() -> void:
	_probe.call_deferred()

func _typed(value: Variant) -> bool:
	return value is Dictionary and value.get_typed_key_builtin() == TYPE_STRING \
		and value.get_typed_value_builtin() == TYPE_PACKED_VECTOR4_ARRAY

func _round_trip(resource: Resource, expected: Dictionary, extension: String) -> bool:
	var path := "user://named-mesh-tangents-%d.%s" % [OS.get_process_id(), extension]
	if ResourceSaver.save(resource, path) != OK:
		return false
	var copy := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var removed := DirAccess.remove_absolute(path) == OK
	if not removed or copy == null:
		return false
	var stored: Variant = copy.get("namedTangents")
	return _typed(stored) and stored == expected

func _probe() -> void:
	var script := load("res://scripts/kotlin_named_mesh_tangents.kt") as Script
	var resource := script.new() as Resource if script and script.can_instantiate() else null
	if resource == null:
		print("NAMED_MESH_TANGENTS_RESULT failures=1")
		quit(1)
		return
	var tangents := PackedVector4Array([Vector4(1, 0, 0, 1), Vector4(0, 1, 0, -1), Vector4(-1, 0, 0, 1)])
	var expected: Dictionary[String, PackedVector4Array] = {
		"切线🎮": tangents,
		"bad_sign": PackedVector4Array([Vector4(1, 0, 0, 0), tangents[1], tangents[2]]),
		"bad_axis": PackedVector4Array([Vector4(0, 0, 1, 1), tangents[1], tangents[2]]),
		"short": PackedVector4Array([tangents[0]]),
		"empty": PackedVector4Array(),
	}
	var initial: Variant = resource.get("namedTangents")
	var defaults: bool = _typed(initial) and initial.is_empty()
	var metadata := resource.get_property_list().any(func(info: Dictionary):
		return info.name == &"namedTangents" and info.type == TYPE_DICTIONARY and info.hint == PROPERTY_HINT_TYPE_STRING \
			and info.hint_string in ["%d:;%d:" % [TYPE_STRING, TYPE_PACKED_VECTOR4_ARRAY],
				"%d/0:;%d/0:" % [TYPE_STRING, TYPE_PACKED_VECTOR4_ARRAY]] \
			and (info.usage & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR))
	var input := expected.duplicate()
	var reflected: Variant = resource.call("echo_tangents", input)
	var exact: bool = _typed(reflected) and reflected == expected
	resource.set("namedTangents", reflected)
	input["切线🎮"] = PackedVector4Array()
	var detached: bool = reflected == expected and resource.get("namedTangents") == expected
	reflected["bad_axis"] = PackedVector4Array([Vector4.ONE])
	var copied: Variant = resource.get("namedTangents")
	copied["切线🎮"] = PackedVector4Array()
	detached = detached and resource.get("namedTangents") == expected

	var target := ImporterMesh.new()
	var selection_refused := true
	for name in ["missing", "bad_sign", "bad_axis", "short", "empty"]:
		selection_refused = selection_refused and resource.call("append_surface", target, name) == false
	selection_refused = selection_refused and target.get_surface_count() == 0
	var expected_tangents := PackedFloat32Array([1, 0, 0, 1, 0, 1, 0, -1, -1, 0, 0, 1])
	var imported: bool = resource.call("append_surface", target, "切线🎮") == true 		and target.get_surface_count() == 1 and target.get_surface_name(0) == "切线🎮" 		and target.get_surface_arrays(0)[Mesh.ARRAY_TANGENT] == expected_tangents
	var mesh := target.get_mesh() if imported else null
	var baked := mesh != null and mesh.get_surface_count() == 1 and mesh.surface_get_primitive_type(0) == Mesh.PRIMITIVE_TRIANGLES
	if baked:
		var arrays := mesh.surface_get_arrays(0)
		var actual: PackedFloat32Array = arrays[Mesh.ARRAY_TANGENT]
		baked = arrays[Mesh.ARRAY_VERTEX].size() == 3 and arrays[Mesh.ARRAY_NORMAL].size() == 3 			and actual.size() == expected_tangents.size()
		if baked:
			for index in range(expected_tangents.size()):
				baked = baked and absf(actual[index] - expected_tangents[index]) < 0.001
	selection_refused = selection_refused and resource.call("append_surface", target, "bad_sign") == false 		and target.get_surface_count() == 1 and target.get_surface_arrays(0)[Mesh.ARRAY_TANGENT] == expected_tangents
	var binary := _round_trip(resource, expected, "res")
	var text := _round_trip(resource, expected, "tres")
	var weak: WeakRef = weakref(target)
	var weak_mesh: WeakRef = weakref(mesh)
	mesh = null
	target = null
	if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
		var gc := Node.new()
		gc.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _frame in range(3):
			gc.call("CollectWrappers")
			await process_frame
		gc.free()
	await process_frame
	var released := weak.get_ref() == null and weak_mesh.get_ref() == null
	print("NAMED_MESH_TANGENTS_SHARED defaults=", defaults, " metadata=", metadata, " exact=", exact,
		" detached=", detached, " imported=", imported, " baked=", baked, " selection_refused=", selection_refused,
		" binary=", binary, " text=", text, " released=", released)
	var passed: bool = defaults and metadata and exact and detached and imported and baked and selection_refused \
		and binary and text and released
	if not "--shared" in OS.get_cmdline_user_args():
		passed = _limits(resource, expected) and passed
	print("NAMED_MESH_TANGENTS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)

func _limits(resource: Resource, expected: Dictionary) -> bool:
	var full := PackedVector4Array()
	full.resize(4096)
	var last: Variant = resource.callv("echo_tangents", [{"/".repeat(256): full}])
	var limits: bool = _typed(last) and last["/".repeat(256)] == full
	var too_many := {}
	for i in range(257):
		too_many[str(i)] = PackedVector4Array()
	var malformed := [
		{&"indices": full}, {"indices": PackedVector3Array([Vector3.ONE])}, {"indices": [2]},
		{"indices": null}, {"indices": PackedVector4Array([Vector4(INF, 0, 0, 0)])},
		{"bound": full, "extra": PackedVector4Array([Vector4.ZERO])}, too_many,
		{"🎮".repeat(257): PackedVector4Array()},
	]
	var refused := true
	for invalid: Dictionary in malformed:
		refused = resource.callv("echo_tangents", [invalid]) == null and refused
		resource.set("namedTangents", invalid)
		refused = refused and resource.get("namedTangents") == expected
	var overflow_refused: bool = resource.call("invalid_tangents") == null
	var reverted: Variant = resource.property_get_revert("namedTangents")
	var typed_revert: bool = _typed(reverted) and reverted.is_empty()
	resource.set("namedTangents", {})
	var stored: Variant = resource.get("namedTangents")
	var cleared: bool = _typed(stored) and stored.is_empty()
	print("NAMED_MESH_TANGENTS_KOTLIN limits=", limits, " refused=", refused, " overflow_refused=", overflow_refused,
		" reverted=", typed_revert, " cleared=", cleared)
	return limits and refused and overflow_refused and typed_revert and cleared
