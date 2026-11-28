extends Node2D

# P5-320 — matrix 1.4 (数学/内置结构体: builtin math structs as method boundary types) parity, run in BOTH the Kotlin
# project and the official C# reference project by parity/csharp_reference.py, which swaps
# res://scripts/math_meta_store.kt -> res://scripts/MathMetaStore.cs and compares every MATH_META line. The channel is
# the engine's real method-metadata path (Script.get_script_method_list / Callable.get_argument_count) and real
# dispatch (Object.call); nothing here reads a language-private ledger. A GDScript twin is declared in this same file
# for each operation, so the engine's own native language anchors the arithmetic and the published struct shape.
#
# Cells that must hold in BOTH languages increment `failures`: each builtin struct publishes its own Variant type code
# (Vector2/Vector2i/Rect2/Color/Transform2D/Transform3D/Vector3) with hint=PROPERTY_HINT_NONE(0), an empty hint_string
# and no VARARG flag, a C# double / Kotlin Double publishes FLOAT, and every value round-trips exactly — the components
# below are chosen float32-exact so equality is meaningful in this single-precision build. C# recognizes a GodotSharp
# struct by name (MarshalUtils.cs:127, :134-148) and maps it to the matching VariantType (:43-:57, double->Float :41),
# hardcoding hint=0/"" for every method arg/return (ScriptMethodsGenerator.cs:361-375); Kotlin crosses the same structs
# through one codec (MathMarshalling.kt, proven on every boundary channel by math_probe) and publishes the same codes.
#
# The transform cells are the row/column trap: `t * p` applies the basis COLUMNS plus the origin (C#
# Transform2D.cs:483 / Transform3D.cs:422, Kotlin `xform`), and the bases below are deliberately non-symmetric, so a
# transposed basis answers a different vector and fails rather than agreeing by accident.
#
# Printed as data, never asserted as a shared pass/fail: the per-argument/return usage bits and class_name. A math slot
# has no enum class and is not a Variant, so Kotlin's methodValueUsage answers PROPERTY_USAGE_DEFAULT
# (KotlinScriptMethods.kt:56-61) like C#'s PropertyUsageFlags.Default (ScriptMethodsGenerator.cs:363), and neither fills
# class_name for a non-Object type (:368-372). Every call here is well-typed, so neither side prints an engine ERROR
# line; the wrong-type refusal (Kotlin refuses a Vector3 for a Vector2 parameter) is already runtime-proven by
# math_probe E and is not a cell of this driver.

var failures := 0
var holder = null
var store_res = null

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("MATH_META_FAIL ", detail)

func _method(list: Array, name: String) -> Variant:
	for entry in list:
		if str(entry["name"]) == name:
			return entry
	return null

func _meta(entry: Variant) -> String:
	if entry == null:
		return "missing"
	var out := ""
	for i in range(int(entry["args"].size())):
		out += "arg%d_type=%s arg%d_hint=%s " % [i, str(entry["args"][i]["type"]), i, str(entry["args"][i]["hint"])]
	out += "ret_type=%s ret_hint=%s flags=%s" % [str(entry["return"]["type"]), str(entry["return"]["hint"]),
		str(entry["flags"])]
	return out

func _shape(entry: Variant, name: String, arg_types: Array, ret_type: int) -> void:
	_check(entry != null, "%s is missing from the Script method list" % name)
	if entry == null:
		return
	_check(int(entry["args"].size()) == arg_types.size(),
		"%s args=%s want=%d" % [name, str(entry["args"].size()), arg_types.size()])
	for i in range(arg_types.size()):
		if i < int(entry["args"].size()):
			_check(int(entry["args"][i]["type"]) == int(arg_types[i]),
				"%s arg%d type=%s want=%d" % [name, i, str(entry["args"][i]["type"]), int(arg_types[i])])
	_check(int(entry["return"]["type"]) == ret_type,
		"%s return type=%s want=%d" % [name, str(entry["return"]["type"]), ret_type])
	_check((int(entry["flags"]) & METHOD_FLAG_VARARG) == 0, "%s carries the vararg flag: %s" % [name, str(entry)])

func twin_add(a: Vector2, b: Vector2) -> Vector2:
	return a + b

func twin_step(c: Vector2i, n: int) -> Vector2i:
	return c + Vector2i(n, n)

func twin_grow(r: Rect2, by: float) -> Rect2:
	return Rect2(r.position.x - by, r.position.y - by, r.size.x + 2 * by, r.size.y + 2 * by)

func twin_lerp(a: Color, b: Color, w: float) -> Color:
	return a.lerp(b, w)

func twin_xform2(t: Transform2D, p: Vector2) -> Vector2:
	return t * p

func twin_xform3(t: Transform3D, p: Vector3) -> Vector3:
	return t * p

func _ready() -> void:
	print("MATH_META_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	store_res = load("res://scripts/math_meta_store.kt")
	holder = Node2D.new()
	holder.name = "Holder"
	holder.set_script(store_res)
	add_child(holder)
	_state()
	_add()
	_step()
	_grow()
	_lerp()
	_xform2()
	_xform3()
	_plain()
	_arity()
	_hints()
	_usage()
	_class_names()
	_twin_types()
	_mesh_arrays()
	_mesh_skin()
	_mesh_custom_channels()
	_point_geometry()
	print("MATH_META_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "math_meta_probe", failures)

func _mesh_arrays() -> void:
	var fixture := load("res://scripts/kotlin_primitive_mesh_probe.kt") as Script
	var mesh := BoxMesh.new()
	mesh.set_script(fixture)
	var first := mesh.get_aabb()
	var initial: bool = first == AABB(Vector3.ZERO, Vector3(2, 3, 0)) and mesh.call("kotlin_mesh_calls") == 1
	mesh.call("kotlin_set_width", 5.0)
	mesh.request_update()
	var revised := mesh.get_aabb()
	var updated: bool = revised == AABB(Vector3.ZERO, Vector3(5, 3, 0)) and mesh.call("kotlin_mesh_calls") == 2
	var arrays = mesh.call("_create_mesh_array")
	var slots: bool = arrays is Array and arrays.size() == Mesh.ARRAY_MAX \
		and arrays[Mesh.ARRAY_VERTEX] is PackedVector3Array and arrays[Mesh.ARRAY_VERTEX].size() == 4 \
		and arrays[Mesh.ARRAY_NORMAL] == PackedVector3Array([Vector3.BACK, Vector3.BACK, Vector3.BACK, Vector3.BACK]) \
		and arrays[Mesh.ARRAY_TEX_UV] == PackedVector2Array([Vector2.ZERO, Vector2.RIGHT, Vector2.ONE, Vector2.DOWN]) \
		and arrays[Mesh.ARRAY_INDEX] == PackedInt32Array([0, 1, 2, 0, 2, 3]) \
		and arrays[Mesh.ARRAY_TANGENT] == PackedFloat32Array([1, 0, 0, 1, 1, 0, 0, 1, 1, 0, 0, 1, 1, 0, 0, 1]) \
		and arrays[Mesh.ARRAY_COLOR] == PackedColorArray([Color.RED, Color.LIME, Color.BLUE, Color.WHITE]) \
		and arrays[Mesh.ARRAY_TEX_UV2] == PackedVector2Array([Vector2.ZERO, Vector2(0.5, 0), Vector2(0.5, 0.5), Vector2(0, 0.5)]) \
		and arrays[Mesh.ARRAY_BONES] == null
	# The Kotlin boundary refuses bad index data before the renderer sees it.
	if mesh.has_method("kotlin_set_invalid_index"):
		mesh.call("kotlin_set_invalid_index", true)
		mesh.request_update()
		var refused := mesh.get_aabb() == AABB(Vector3(-0.5, -0.5, -0.5), Vector3.ONE)
		mesh.call("kotlin_set_invalid_index", false)
		mesh.request_update()
		_check(refused and mesh.get_aabb() == revised and mesh.call("kotlin_mesh_calls") == 5,
			"PrimitiveMesh did not recover cleanly from malformed indices")
	if mesh.has_method("kotlin_set_invalid_tangents"):
		mesh.call("kotlin_set_invalid_tangents", true)
		mesh.request_update()
		var refused := mesh.get_aabb() == AABB(Vector3(-0.5, -0.5, -0.5), Vector3.ONE)
		mesh.call("kotlin_set_invalid_tangents", false)
		mesh.request_update()
		var recovered: bool = mesh.get_aabb() == revised and mesh.call("kotlin_mesh_calls") == 7
		print("PRIMITIVE_MESH_CHANNELS invalid_tangents_refused=", refused, " recovered=", recovered)
		_check(refused and recovered, "PrimitiveMesh did not recover cleanly from malformed tangents")
	mesh.set_script(null)
	mesh.request_update()
	var detached: bool = mesh.get_aabb() == AABB(Vector3(-0.5, -0.5, -0.5), Vector3.ONE)
	_check(initial and updated and slots and detached, "PrimitiveMesh callback failed to build, update, or restore geometry")
	print("MATH_META_PRIMITIVE_MESH initial=", initial, " updated=", updated, " slots=", slots, " detached=", detached)

func _skin_slots(arrays: Variant, influences: int) -> bool:
	if arrays is not Array or arrays.size() != Mesh.ARRAY_MAX:
		return false
	var bones: Variant = arrays[Mesh.ARRAY_BONES]
	var weights: Variant = arrays[Mesh.ARRAY_WEIGHTS]
	if influences == 0:
		return bones == null and weights == null
	var count := 4 * influences
	if bones is not PackedInt32Array or weights is not PackedFloat32Array or bones.size() != count or weights.size() != count:
		return false
	for index in range(count):
		var slot := index % influences
		var expected_weight := 0.75 if slot == 0 else (0.25 if slot == influences - 1 else 0.0)
		if bones[index] != (65535 if index == count - 1 else index) or weights[index] != expected_weight:
			return false
	return true

func _mesh_skin() -> void:
	var mesh := BoxMesh.new()
	mesh.set_script(load("res://scripts/kotlin_primitive_mesh_probe.kt") as Script)
	var absent := _skin_slots(mesh.call("_create_mesh_array"), 0)
	var updated := mesh.get_aabb() == AABB(Vector3.ZERO, Vector3(2, 3, 0))
	var four := false
	var eight := false
	for influences in [4, 8]:
		mesh.call("kotlin_set_width", float(influences))
		mesh.call("kotlin_set_skin_influences", influences)
		var before: int = mesh.call("kotlin_mesh_calls")
		mesh.request_update()
		updated = updated and mesh.get_aabb() == AABB(Vector3.ZERO, Vector3(influences, 3, 0)) \
			and mesh.call("kotlin_mesh_calls") == before + 1
		var arrays: Variant = mesh.call("_create_mesh_array")
		var matched := _skin_slots(arrays, influences)
		if matched:
			var tool := SurfaceTool.new()
			tool.create_from_arrays(arrays)
			tool.set_skin_weight_count(SurfaceTool.SKIN_4_WEIGHTS if influences == 4 else SurfaceTool.SKIN_8_WEIGHTS)
			matched = _skin_slots(tool.commit_to_arrays(), influences)
		if influences == 4:
			four = matched
		else:
			eight = matched

	var kotlin_boundary := mesh.has_method("kotlin_set_skin_fault")
	if kotlin_boundary:
		var refused := 0
		var recovered := 0
		for fault in range(1, 10):
			mesh.call("kotlin_set_skin_fault", fault)
			mesh.call("kotlin_set_skin_influences", 6 if fault == 9 else 8)
			mesh.request_update()
			if mesh.get_aabb() == AABB(Vector3(-0.5, -0.5, -0.5), Vector3.ONE):
				refused += 1
			mesh.call("kotlin_set_skin_fault", 0)
			mesh.call("kotlin_set_skin_influences", 8)
			mesh.request_update()
			if mesh.get_aabb() == AABB(Vector3.ZERO, Vector3(8, 3, 0)):
				recovered += 1
		print("PRIMITIVE_MESH_SKIN refused=", refused, " recovered=", recovered)
		_check(refused == 9 and recovered == 9, "PrimitiveMesh must reject malformed skin and recover")

	mesh.call("kotlin_set_skin_influences", 0)
	mesh.request_update()
	var cleared := _skin_slots(mesh.call("_create_mesh_array"), 0)
	mesh.set_script(null)
	mesh.request_update()
	var detached := mesh.get_aabb() == AABB(Vector3(-0.5, -0.5, -0.5), Vector3.ONE)
	var lifetime: WeakRef = weakref(mesh)
	mesh = null
	var released: bool = lifetime.get_ref() == null
	if kotlin_boundary:
		print("PRIMITIVE_MESH_SKIN released=", released)
		_check(released, "Detached Kotlin PrimitiveMesh must release its native resource")
	print("MATH_META_PRIMITIVE_SKIN absent=", absent, " four=", four, " eight=", eight,
		" updated=", updated, " cleared=", cleared, " detached=", detached)
	_check(absent and four and eight and updated and cleared and detached,
		"PrimitiveMesh skin callback, CPU reconstruction, or detach failed")

func _custom_slots_match(arrays: Array, mask: int) -> bool:
	if arrays.size() != Mesh.ARRAY_MAX:
		return false
	for slot in range(4):
		var value: Variant = arrays[Mesh.ARRAY_CUSTOM0 + slot]
		if (mask & (1 << slot)) == 0:
			if value != null:
				return false
		else:
			var expected := PackedByteArray()
			for index in range(16):
				expected.append((slot * 51 + index * 73) % 256)
			if value is not PackedByteArray or value != expected:
				return false
	return true

func _mesh_custom_channels() -> void:
	var mesh := BoxMesh.new()
	mesh.set_script(load("res://scripts/kotlin_primitive_mesh_probe.kt") as Script)
	var absent := _custom_slots_match(mesh.get_mesh_arrays(), 0)
	mesh.call("kotlin_set_width", 6.0)
	mesh.call("kotlin_set_custom_mask", 15)
	var before: int = mesh.call("kotlin_mesh_calls")
	mesh.request_update()
	var arrays := mesh.get_mesh_arrays()
	var all_channels := _custom_slots_match(arrays, 15)
	var updated: bool = mesh.get_aabb() == AABB(Vector3.ZERO, Vector3(6, 3, 0)) \
		and mesh.call("kotlin_mesh_calls") == before + 1
	var cpu_round_trip := false
	if all_channels:
		var copy := ArrayMesh.new()
		copy.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		var flags := Mesh.ARRAY_FORMAT_CUSTOM0 | Mesh.ARRAY_FORMAT_CUSTOM1 | Mesh.ARRAY_FORMAT_CUSTOM2 | Mesh.ARRAY_FORMAT_CUSTOM3
		cpu_round_trip = copy.get_surface_count() == 1 and (copy.surface_get_format(0) & flags) == flags \
			and _custom_slots_match(copy.surface_get_arrays(0), 15)
	mesh.call("kotlin_set_custom_mask", 10)
	mesh.request_update()
	var sparse := _custom_slots_match(mesh.get_mesh_arrays(), 10)
	mesh.call("kotlin_set_custom_mask", 0)
	mesh.request_update()
	var cleared := _custom_slots_match(mesh.get_mesh_arrays(), 0)

	if mesh.has_method("kotlin_set_custom_fault"):
		var rejected := 0
		var recovered := 0
		mesh.call("kotlin_set_custom_mask", 15)
		for fault in range(1, 4):
			mesh.call("kotlin_set_custom_fault", fault)
			mesh.request_update()
			if mesh.get_aabb() == AABB(Vector3(-0.5, -0.5, -0.5), Vector3.ONE) and _custom_slots_match(mesh.get_mesh_arrays(), 0):
				rejected += 1
			mesh.call("kotlin_set_custom_fault", 0)
			mesh.request_update()
			if mesh.get_aabb() == AABB(Vector3.ZERO, Vector3(6, 3, 0)) and _custom_slots_match(mesh.get_mesh_arrays(), 15):
				recovered += 1
		print("PRIMITIVE_MESH_CUSTOM rejected=", rejected, " recovered=", recovered)
		_check(rejected == 3 and recovered == 3, "PrimitiveMesh must reject malformed custom channels atomically")

	mesh.set_script(null)
	mesh.request_update()
	var detached := mesh.get_aabb() == AABB(Vector3(-0.5, -0.5, -0.5), Vector3.ONE) and _custom_slots_match(mesh.get_mesh_arrays(), 0)
	print("MATH_META_PRIMITIVE_CUSTOM absent=", absent, " all_channels=", all_channels, " updated=", updated,
		" cpu_round_trip=", cpu_round_trip, " sparse=", sparse, " cleared=", cleared, " detached=", detached)
	_check(absent and all_channels and updated and cpu_round_trip and sparse and cleared and detached,
		"PrimitiveMesh custom bytes must survive geometry update, copy, removal, and detach")

func _point_geometry() -> void:
	var fixture := load("res://scripts/kotlin_point_mesh_probe.kt") as Script
	var mesh := PointMesh.new()
	mesh.set_script(fixture)
	var point := Vector3(2, 3, 4)
	var initial: bool = mesh.get_aabb() == AABB(point, Vector3.ZERO) and mesh.call("kotlin_point_calls") == 1
	var emitted: Variant = mesh.call("_create_mesh_array") if initial else null
	initial = initial and emitted is Array and emitted.size() == Mesh.ARRAY_MAX \
		and emitted[Mesh.ARRAY_VERTEX] == PackedVector3Array([point]) and emitted[Mesh.ARRAY_INDEX] == null
	mesh.call("kotlin_set_point_mode", 1)
	mesh.request_update()
	var two_points := AABB(point, Vector3(3, 4, 5))
	var indexed: bool = mesh.get_aabb() == two_points \
		and mesh.call("kotlin_point_calls") == 3
	emitted = mesh.call("_create_mesh_array") if indexed else null
	indexed = indexed and emitted is Array and emitted.size() == Mesh.ARRAY_MAX \
		and emitted[Mesh.ARRAY_INDEX] == PackedInt32Array([1, 0])

	if mesh.has_method("kotlin_point_boundary_probe"):
		var refused := 0
		for mode in [2, 3, 4]:
			mesh.call("kotlin_set_point_mode", mode)
			mesh.flip_faces = mode == 4
			mesh.request_update()
			if mesh.get_aabb() == AABB():
				refused += 1
		mesh.call("kotlin_set_point_mode", 1)
		mesh.flip_faces = false
		mesh.request_update()
		var recovered := mesh.get_aabb() == two_points
		var triangles := BoxMesh.new()
		triangles.set_script(fixture)
		var triangle_guard := triangles.get_aabb() == AABB(Vector3(-0.5, -0.5, -0.5), Vector3.ONE)
		triangles.set_script(null)
		print("PRIMITIVE_MESH_POINTS refused=", refused, " recovered=", recovered, " triangle_guard=", triangle_guard)
		_check(refused == 3 and recovered and triangle_guard, "Invalid point geometry must fall back without changing triangle rules")

	mesh.set_script(null)
	mesh.request_update()
	var detached := mesh.get_aabb() == AABB()
	print("MATH_META_PRIMITIVE_POINTS single=", initial, " indexed=", indexed, " detached=", detached)
	_check(initial and indexed and detached, "PointMesh override must author one point or an indexed pair")

# --- 1.4 the identity witness: a declared property still reads its String beside the struct methods (shared) -------
func _state() -> void:
	var answer = holder.call("kotlin_state")
	_check(str(answer) == "script=MathMetaStore label=mathmeta",
		"kotlin_state()=%s want=script=MathMetaStore label=mathmeta" % str(answer))
	print("MATH_META_STATE call=", answer)

# --- 1.4 the row's own trigger action `Vector2 + Vector2`: VECTOR2 in and out, exact components (shared) -----------
func _add() -> void:
	var entry = _method(store_res.get_script_method_list(), "kotlin_add")
	var a := Vector2(1.5, 2.0)
	var b := Vector2(-0.5, 4.25)
	var answer = holder.call("kotlin_add", a, b)
	var twin := twin_add(a, b)
	_check(typeof(answer) == TYPE_VECTOR2, "kotlin_add answered type=%s want=VECTOR2" % str(typeof(answer)))
	_check(answer == Vector2(1.0, 6.25), "kotlin_add(%s, %s)=%s want=(1, 6.25)" % [str(a), str(b), str(answer)])
	_check(twin == Vector2(1.0, 6.25), "twin_add=%s want=(1, 6.25)" % str(twin))
	_shape(entry, "kotlin_add", [TYPE_VECTOR2, TYPE_VECTOR2], TYPE_VECTOR2)
	print("MATH_META_ADD ", _meta(entry), " call=", str(answer), " twin=", str(twin))

# --- 1.4 Vector2i keeps its own int32 struct code beside a Long argument, it is not flattened to INT (shared) ------
func _step() -> void:
	var entry = _method(store_res.get_script_method_list(), "kotlin_step")
	var c := Vector2i(3, -4)
	var answer = holder.call("kotlin_step", c, 2)
	var twin := twin_step(c, 2)
	_check(typeof(answer) == TYPE_VECTOR2I, "kotlin_step answered type=%s want=VECTOR2I" % str(typeof(answer)))
	_check(answer == Vector2i(5, -2), "kotlin_step(%s, 2)=%s want=(5, -2)" % [str(c), str(answer)])
	_check(twin == Vector2i(5, -2), "twin_step=%s want=(5, -2)" % str(twin))
	_shape(entry, "kotlin_step", [TYPE_VECTOR2I, TYPE_INT], TYPE_VECTOR2I)
	print("MATH_META_STEP ", _meta(entry), " call=", str(answer), " twin=", str(twin))

# --- 1.4 Rect2 in and out beside a Double: rebuilt componentwise, the Double publishes FLOAT (shared) --------------
func _grow() -> void:
	var entry = _method(store_res.get_script_method_list(), "kotlin_grow")
	var r := Rect2(0.0, 0.0, 8.0, 4.0)
	var answer = holder.call("kotlin_grow", r, 1.0)
	var twin := twin_grow(r, 1.0)
	_check(typeof(answer) == TYPE_RECT2, "kotlin_grow answered type=%s want=RECT2" % str(typeof(answer)))
	_check(answer == Rect2(-1.0, -1.0, 10.0, 6.0), "kotlin_grow(%s, 1)=%s want=(-1, -1, 10, 6)" % [str(r), str(answer)])
	_check(twin == Rect2(-1.0, -1.0, 10.0, 6.0), "twin_grow=%s want=(-1, -1, 10, 6)" % str(twin))
	_shape(entry, "kotlin_grow", [TYPE_RECT2, TYPE_FLOAT], TYPE_RECT2)
	print("MATH_META_GROW ", _meta(entry), " call=", str(answer), " twin=", str(twin))

# --- 1.4 Color in and out: four float32 channels through the engine's own lerp (shared) ----------------------------
func _lerp() -> void:
	var entry = _method(store_res.get_script_method_list(), "kotlin_lerp")
	var a := Color(1.0, 0.0, 0.0, 1.0)
	var b := Color(0.0, 0.0, 1.0, 1.0)
	var answer = holder.call("kotlin_lerp", a, b, 0.5)
	var twin := twin_lerp(a, b, 0.5)
	_check(typeof(answer) == TYPE_COLOR, "kotlin_lerp answered type=%s want=COLOR" % str(typeof(answer)))
	_check(answer == Color(0.5, 0.0, 0.5, 1.0), "kotlin_lerp=%s want=(0.5, 0, 0.5, 1)" % str(answer))
	_check(twin == Color(0.5, 0.0, 0.5, 1.0), "twin_lerp=%s want=(0.5, 0, 0.5, 1)" % str(twin))
	_shape(entry, "kotlin_lerp", [TYPE_COLOR, TYPE_COLOR, TYPE_FLOAT], TYPE_COLOR)
	print("MATH_META_LERP ", _meta(entry), " call=", str(answer), " twin=", str(twin))

# --- 1.4 Transform2D applied to a Vector2: a non-symmetric basis, so a transposed apply fails (shared) -------------
func _xform2() -> void:
	var entry = _method(store_res.get_script_method_list(), "kotlin_xform2")
	var t := Transform2D(Vector2(0.0, 1.0), Vector2(-1.0, 0.0), Vector2(5.0, -3.0))
	var p := Vector2(2.0, 4.0)
	var answer = holder.call("kotlin_xform2", t, p)
	var twin := twin_xform2(t, p)
	_check(typeof(answer) == TYPE_VECTOR2, "kotlin_xform2 answered type=%s want=VECTOR2" % str(typeof(answer)))
	_check(answer == Vector2(1.0, -1.0), "kotlin_xform2=%s want=(1, -1)" % str(answer))
	_check(twin == Vector2(1.0, -1.0), "twin_xform2=%s want=(1, -1)" % str(twin))
	_shape(entry, "kotlin_xform2", [TYPE_TRANSFORM2D, TYPE_VECTOR2], TYPE_VECTOR2)
	print("MATH_META_XFORM2 ", _meta(entry), " call=", str(answer), " twin=", str(twin))

# --- 1.4 Transform3D applied to a Vector3: basis columns plus origin, non-symmetric on purpose (shared) ------------
func _xform3() -> void:
	var entry = _method(store_res.get_script_method_list(), "kotlin_xform3")
	var t := Transform3D(Vector3(1.0, 2.0, 0.0), Vector3(0.0, 1.0, 3.0), Vector3(4.0, 0.0, 1.0),
		Vector3(5.0, 6.0, 7.0))
	var p := Vector3(1.0, 1.0, 1.0)
	var answer = holder.call("kotlin_xform3", t, p)
	var twin := twin_xform3(t, p)
	_check(typeof(answer) == TYPE_VECTOR3, "kotlin_xform3 answered type=%s want=VECTOR3" % str(typeof(answer)))
	_check(answer == Vector3(10.0, 9.0, 11.0), "kotlin_xform3=%s want=(10, 9, 11)" % str(answer))
	_check(twin == Vector3(10.0, 9.0, 11.0), "twin_xform3=%s want=(10, 9, 11)" % str(twin))
	_shape(entry, "kotlin_xform3", [TYPE_TRANSFORM3D, TYPE_VECTOR3], TYPE_VECTOR3)
	print("MATH_META_XFORM3 ", _meta(entry), " call=", str(answer), " twin=", str(twin))

# --- 1.4 a plain Long method, the negative-control mutation target: INT arg, the doubled value (shared) ------------
func _plain() -> void:
	var entry = _method(store_res.get_script_method_list(), "kotlin_plain")
	var answer = holder.call("kotlin_plain", 3)
	_check(int(answer) == 6, "kotlin_plain(3)=%s want=6" % str(answer))
	_shape(entry, "kotlin_plain", [TYPE_INT], TYPE_INT)
	if entry != null:
		print("MATH_META_PLAIN args=", entry["args"].size(), " call=", answer)

# --- 1.4 the name-keyed Callable answers the published arity of every struct method (shared) -----------------------
func _arity() -> void:
	var add_arity := Callable(holder, "kotlin_add").get_argument_count()
	var step_arity := Callable(holder, "kotlin_step").get_argument_count()
	var grow_arity := Callable(holder, "kotlin_grow").get_argument_count()
	var lerp_arity := Callable(holder, "kotlin_lerp").get_argument_count()
	var x2_arity := Callable(holder, "kotlin_xform2").get_argument_count()
	var x3_arity := Callable(holder, "kotlin_xform3").get_argument_count()
	_check(add_arity == 2, "kotlin_add name-keyed arity=%s want=2" % str(add_arity))
	_check(step_arity == 2, "kotlin_step name-keyed arity=%s want=2" % str(step_arity))
	_check(grow_arity == 2, "kotlin_grow name-keyed arity=%s want=2" % str(grow_arity))
	_check(lerp_arity == 3, "kotlin_lerp name-keyed arity=%s want=3" % str(lerp_arity))
	_check(x2_arity == 2, "kotlin_xform2 name-keyed arity=%s want=2" % str(x2_arity))
	_check(x3_arity == 2, "kotlin_xform3 name-keyed arity=%s want=2" % str(x3_arity))
	print("MATH_META_ARITY add=", add_arity, " step=", step_arity, " grow=", grow_arity, " lerp=", lerp_arity,
		" xform2=", x2_arity, " xform3=", x3_arity)

# --- 1.4 every struct arg/return publishes hint=NONE and an empty hint_string in BOTH languages (shared) -----------
func _hints() -> void:
	var list = store_res.get_script_method_list()
	var all_none := true
	var all_empty := true
	for name in ["kotlin_add", "kotlin_step", "kotlin_grow", "kotlin_lerp", "kotlin_xform2", "kotlin_xform3",
			"kotlin_plain"]:
		var entry = _method(list, name)
		if entry == null:
			all_none = false
			all_empty = false
			continue
		for arg in entry["args"]:
			if int(arg["hint"]) != PROPERTY_HINT_NONE:
				all_none = false
			if str(arg["hint_string"]) != "":
				all_empty = false
		if int(entry["return"]["hint"]) != PROPERTY_HINT_NONE:
			all_none = false
		if str(entry["return"]["hint_string"]) != "":
			all_empty = false
	_check(all_none, "a struct arg/return publishes a non-NONE hint")
	_check(all_empty, "a struct arg/return publishes a non-empty hint_string")
	print("MATH_META_HINTS hint_none=", all_none, " hint_string_empty=", all_empty)

# --- 1.4 the per-argument/return usage bits are recorded as data (a math slot is DEFAULT on both sides) ------------
func _arg_usage(entry: Variant, index: int) -> int:
	if entry == null or int(entry["args"].size()) <= index:
		return -1
	return int(entry["args"][index]["usage"])

func _ret_usage(entry: Variant) -> int:
	if entry == null:
		return -1
	return int(entry["return"]["usage"])

func _usage() -> void:
	var list = store_res.get_script_method_list()
	var add_e = _method(list, "kotlin_add")
	var grow_e = _method(list, "kotlin_grow")
	var x3_e = _method(list, "kotlin_xform3")
	print("MATH_META_USAGE add_arg0=", _arg_usage(add_e, 0), " add_ret=", _ret_usage(add_e),
		" grow_arg0=", _arg_usage(grow_e, 0), " grow_arg1=", _arg_usage(grow_e, 1), " grow_ret=", _ret_usage(grow_e),
		" xform3_arg0=", _arg_usage(x3_e, 0), " xform3_ret=", _ret_usage(x3_e))

# --- 1.4 the class_name is recorded as data (empty on both sides for a non-Object struct type) ---------------------
func _arg_class(entry: Variant, index: int) -> String:
	if entry == null or int(entry["args"].size()) <= index:
		return "<none>"
	return str(entry["args"][index]["class_name"])

func _ret_class(entry: Variant) -> String:
	if entry == null:
		return "<none>"
	return str(entry["return"]["class_name"])

func _class_names() -> void:
	var list = store_res.get_script_method_list()
	var add_e = _method(list, "kotlin_add")
	var x3_e = _method(list, "kotlin_xform3")
	print("MATH_META_CLASS add_arg0=", _arg_class(add_e, 0), " add_ret=", _ret_class(add_e),
		" xform3_arg0=", _arg_class(x3_e, 0), " xform3_ret=", _ret_class(x3_e))

# --- 1.4 the GDScript twin's own published type/hint anchors the native boundary shape (data, identical both runs) -
func _type_hint(entry: Variant, index: int) -> String:
	if entry == null or int(entry["args"].size()) <= index:
		return "-1/-1"
	return "%d/%d" % [int(entry["args"][index]["type"]), int(entry["args"][index]["hint"])]

func _twin_types() -> void:
	var list = get_script().get_script_method_list()
	print("MATH_META_TWIN_TYPES add_arg0=", _type_hint(_method(list, "twin_add"), 0),
		" step_arg0=", _type_hint(_method(list, "twin_step"), 0),
		" grow_arg0=", _type_hint(_method(list, "twin_grow"), 0),
		" lerp_arg0=", _type_hint(_method(list, "twin_lerp"), 0),
		" xform2_arg0=", _type_hint(_method(list, "twin_xform2"), 0),
		" xform3_arg0=", _type_hint(_method(list, "twin_xform3"), 0))