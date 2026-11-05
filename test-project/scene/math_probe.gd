extends Node

# P2-1 — Vector2/Vector2i/Vector3/Rect2/Color across every script boundary channel, on every target in dev.PROBES.
#
# Values are chosen to be exact in float32 so equality is meaningful (the build is single-precision: a Kotlin Double
# component rounds to float32 crossing in, exactly as a GDScript Vector2 built from a 64-bit literal does).

signal pinged(where: Vector3, area: Rect2, shade: Color)

const STORE_PATH := "res://scripts/math_store.kt"
var failures := 0
var store = null
var emitted := []

func _ready() -> void:
	print("MATH_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	var script = ResourceLoader.load(STORE_PATH)
	_check(script != null, "A", "math_store.kt did not load")
	if script == null:
		_finish()
		return
	store = Node.new()
	store.name = "MathStore"
	store.set_script(script)
	add_child(store)

	# B: parameters and returns, one per kind, each value read back exactly.
	var sum = store.call("kotlin_add", Vector2(1.5, 2.0), Vector2(-0.5, 4.25))
	_check(typeof(sum) == TYPE_VECTOR2 and sum == Vector2(1.0, 6.25), "B", "kotlin_add answered %s" % str(sum))
	var step = store.call("kotlin_step", Vector2i(3, -4), 2)
	_check(typeof(step) == TYPE_VECTOR2I and step == Vector2i(5, -2), "B", "kotlin_step answered %s" % str(step))
	var dot = store.call("kotlin_dot", Vector3(1, 2, 3), Vector3(4, -5, 0.5))
	_check(typeof(dot) == TYPE_FLOAT and is_equal_approx(dot, -4.5), "B", "kotlin_dot answered %s" % str(dot))
	_check(store.call("kotlin_contains", Rect2(0, 0, 4, 2), Vector2(3.5, 1)) == true, "B", "a point inside was outside")
	_check(store.call("kotlin_contains", Rect2(0, 0, 4, 2), Vector2(4, 1)) == false, "B", "the end edge counted as inside")
	var grown = store.call("kotlin_grow", Rect2(1, 2, 3, 4), 0.5)
	_check(typeof(grown) == TYPE_RECT2 and grown == Rect2(0.5, 1.5, 4, 5), "B", "kotlin_grow answered %s" % str(grown))
	var mixed = store.call("kotlin_lerp", Color(0, 0, 0, 1), Color(1, 0.5, 0.25, 0), 0.5)
	_check(typeof(mixed) == TYPE_COLOR and mixed == Color(0.5, 0.25, 0.125, 0.5), "B", "kotlin_lerp answered %s" % str(mixed))

	# C: exported properties — metadata type, the constructor-literal default (read and revert), an engine write.
	var expected := {"offset": [TYPE_VECTOR2, Vector2(1.5, -2)], "cell": [TYPE_VECTOR2I, Vector2i(3, 4)],
		"up": [TYPE_VECTOR3, Vector3(0, 1, 0)], "bounds": [TYPE_RECT2, Rect2(0, 0, 8, 4)],
		"tint": [TYPE_COLOR, Color(1, 0.5, 0.25, 1)]}
	var listed := {}
	for entry in store.get_property_list():
		listed[str(entry["name"])] = entry
	for name in expected:
		var want = expected[name]
		_check(listed.has(name) and int(listed[name]["type"]) == want[0], "C", "%s is listed as %s" % [name, str(listed.get(name))])
		_check(store.get(name) == want[1], "C", "%s reads %s, expected the default %s" % [name, str(store.get(name)), str(want[1])])
		_check(store.property_can_revert(name) and store.property_get_revert(name) == want[1], "C",
			"%s reverts to %s" % [name, str(store.property_get_revert(name))])
	store.set("offset", Vector2(-3, 0.25))
	store.set("cell", Vector2i(-7, 9))
	store.set("tint", Color(0, 1, 0, 0.5))
	var state := str(store.call("kotlin_state"))
	_check(state.contains("offset=Vector2(x=-3.0, y=0.25)") and state.contains("cell=Vector2i(x=-7, y=9)")
			and state.contains("tint=Color(r=0.0, g=1.0, b=0.0, a=0.5)"), "C", "the fields did not follow the writes: %s" % state)
	store.set("offset", Vector3(1, 2, 3))
	_check(store.get("offset") == Vector2(-3, 0.25), "C", "a Vector3 written to a Vector2 export changed it to %s" % str(store.get("offset")))

	# D: a `@Signal` emitting three math values, and a Kotlin closure receiving three.
	store.connect("moved", func(to, at, shade): emitted.append([to, at, shade]))
	store.call("kotlin_emit")
	_check(emitted.size() == 1 and emitted[0][0] == Vector2(-3, 0.25) and emitted[0][1] == Vector2i(-7, 9)
			and emitted[0][2] == Color(0, 1, 0, 0.5), "D", "the moved signal delivered %s" % str(emitted))
	var connection = store.call("kotlin_listen", self, "pinged")
	_check(int(connection) > 0, "D", "kotlin_listen returned %s" % str(connection))
	pinged.emit(Vector3(1, -2, 0.5), Rect2(1, 2, 3, 4), Color(0.25, 0.5, 0.75, 1))
	var heard := str(store.call("kotlin_heard"))
	_check(heard == "VECTOR3|RECT2|COLOR Vector3(x=1.0, y=-2.0, z=0.5) Rect2(position=Vector2(x=1.0, y=2.0), size=Vector2(x=3.0, y=4.0)) Color(r=0.25, g=0.5, b=0.75, a=1.0)",
		"D", "the closure heard %s" % heard)

	_second_batch()
	_paths_and_lists()

	# E: the wrong struct is refused at its index, not converted. One engine line, which dev.py whitelists.
	_refuse_wrong_kind()
	var tail := _probe()
	print("MATH_TAIL=", tail)
	_check(_value(tail, "boundary=") == 0.0, "E", "a Kotlin exception escaped: %s" % tail)
	store.queue_free()
	await get_tree().process_frame
	_finish()

# F/G (P2-2): the second batch. Every value is float32-exact; the transforms are compared against GDScript's own
# operator on the same inputs, so a column/row mix-up in the codec shows up as a different vector.
func _second_batch() -> void:
	_check(store.call("kotlin_echo_vector3i", Vector3i(1, -2, 3)) == Vector3i(2, -1, 4), "F", "Vector3i round trip")
	_check(store.call("kotlin_echo_vector4", Vector4(1, 2, 3, 4)) == Vector4(4, 3, 2, 1), "F", "Vector4 round trip")
	_check(store.call("kotlin_echo_vector4i", Vector4i(1, 2, 3, 4)) == Vector4i(4, 3, 2, 1), "F", "Vector4i round trip")
	_check(store.call("kotlin_echo_rect2i", Rect2i(1, 2, 3, 4)) == 12, "F", "Rect2i area")
	_check(store.call("kotlin_echo_quaternion", Quaternion(0.5, -0.5, 0.25, 0.75)) == Quaternion(-0.5, 0.5, -0.25, 0.75), "F", "Quaternion round trip")
	_check(is_equal_approx(store.call("kotlin_plane_distance", Plane(Vector3(0, 1, 0), 2), Vector3(5, 7, -1)), 5.0), "F", "Plane distance")
	_check(is_equal_approx(store.call("kotlin_echo_aabb", AABB(Vector3(1, 2, 3), Vector3(2, 3, 4))), 24.0), "F", "AABB volume")
	var t2 := Transform2D(Vector2(0, 1), Vector2(-1, 0), Vector2(5, -3))
	var p2 := Vector2(2, 0.5)
	var k2 = store.call("kotlin_xform2", t2, p2)
	_check(k2 == t2 * p2, "F", "Transform2D xform: Kotlin %s, GDScript %s" % [str(k2), str(t2 * p2)])
	var b := Basis(Vector3(0, 1, 0), Vector3(-1, 0, 0), Vector3(0, 0, 2))
	var v := Vector3(1, 2, 3)
	var kb = store.call("kotlin_basis", b, v)
	_check(kb == b * v, "F", "Basis xform: Kotlin %s, GDScript %s (a row/column mix-up answers the transpose)" % [str(kb), str(b * v)])
	_check(store.call("kotlin_echo_basis", b) == b, "F", "Basis round trip answered %s" % str(store.call("kotlin_echo_basis", b)))
	var t3 := Transform3D(b, Vector3(1, -2, 0.5))
	var k3 = store.call("kotlin_xform3", t3, v)
	_check(k3 == t3 * v, "F", "Transform3D xform: Kotlin %s, GDScript %s" % [str(k3), str(t3 * v)])
	_check(store.call("kotlin_echo_transform3d", t3) == t3, "F", "Transform3D round trip")
	var proj := Projection(Vector4(1, 2, 3, 4), Vector4(5, 6, 7, 8), Vector4(9, 10, 11, 12), Vector4(13, 14, 15, 16))
	_check(store.call("kotlin_echo_projection", proj) == proj, "F", "Projection round trip")

	var expected := {"grid": [TYPE_VECTOR3I, Vector3i(1, -2, 3)], "quad": [TYPE_VECTOR4, Vector4(1, 2, 3, 4)],
		"quadi": [TYPE_VECTOR4I, Vector4i(-1, 0, 1, 2)], "tile": [TYPE_RECT2I, Rect2i(0, 0, 16, 8)],
		"spin": [TYPE_QUATERNION, Quaternion(0, 0, 0, 1)], "ground": [TYPE_PLANE, Plane(Vector3(0, 1, 0), 2)],
		"box": [TYPE_AABB, AABB(Vector3(0, 0, 0), Vector3(1, 2, 3))],
		"place2": [TYPE_TRANSFORM2D, Transform2D(Vector2(1, 0), Vector2(0, 1), Vector2(5, -3))],
		"turn": [TYPE_BASIS, Basis(Vector3(0, 1, 0), Vector3(-1, 0, 0), Vector3(0, 0, 1))],
		"place3": [TYPE_TRANSFORM3D, Transform3D(Basis.IDENTITY, Vector3(1, 2, 3))],
		"lens": [TYPE_PROJECTION, Projection.IDENTITY]}
	var listed := {}
	for entry in store.get_property_list():
		listed[str(entry["name"])] = entry
	for name in expected:
		var want = expected[name]
		_check(listed.has(name) and int(listed[name]["type"]) == want[0], "G", "%s is listed as %s" % [name, str(listed.get(name))])
		_check(store.get(name) == want[1], "G", "%s reads %s, expected %s" % [name, str(store.get(name)), str(want[1])])
		_check(store.property_get_revert(name) == want[1], "G", "%s reverts to %s" % [name, str(store.property_get_revert(name))])
	store.set("turn", b)
	_check(store.get("turn") == b, "G", "a Basis write read back as %s" % str(store.get("turn")))
	var placed := []
	store.connect("placed", func(at, box, spin): placed.append([at, box, spin]))
	store.call("kotlin_emit_placed")
	_check(placed.size() == 1 and placed[0][0] == Transform3D(Basis.IDENTITY, Vector3(1, 2, 3))
			and placed[0][1] == AABB(Vector3(0, 0, 0), Vector3(1, 2, 3)) and placed[0][2] == Quaternion(0, 0, 0, 1), "G",
		"the placed signal delivered %s" % str(placed))

# H (P2-10): NodePath on every channel, and the list shapes — a Packed array is accepted where an Array is.
func _paths_and_lists() -> void:
	var child = store.call("kotlin_path_child", NodePath("../Enemies"), "Boss")
	_check(typeof(child) == TYPE_NODE_PATH and child == NodePath("../Enemies/Boss"), "H", "kotlin_path_child answered %s" % str(child))
	var from_text = store.call("kotlin_path_child", "Root", "Leaf")
	_check(from_text == NodePath("Root/Leaf"), "H", "a String for a NodePath parameter answered %s" % str(from_text))
	var listed := {}
	for entry in store.get_property_list():
		listed[str(entry["name"])] = entry
	_check(listed.has("target") and int(listed["target"]["type"]) == TYPE_NODE_PATH, "H", "target is listed as %s" % str(listed.get("target")))
	_check(store.get("target") == NodePath("../Target") and store.property_get_revert("target") == NodePath("../Target"), "H",
		"target reads %s and reverts to %s" % [str(store.get("target")), str(store.property_get_revert("target"))])
	store.set("target", NodePath("Elsewhere"))
	var aimed := []
	store.connect("aimed", func(at): aimed.append(at))
	store.call("kotlin_aim")
	_check(aimed.size() == 1 and typeof(aimed[0]) == TYPE_NODE_PATH and aimed[0] == NodePath("Elsewhere"), "H", "aimed delivered %s" % str(aimed))
	_check(store.call("kotlin_points_sum", [Vector2(1, 2), Vector2(3, 4)]) == Vector2(4, 6), "H", "points from an Array")
	_check(store.call("kotlin_points_sum", PackedVector2Array([Vector2(1, 2), Vector2(-1, 0.5)])) == Vector2(0, 2.5), "H", "points from a PackedVector2Array")
	_check(store.call("kotlin_word_count", PackedStringArray(["a", "b", "c"])) == 3, "H", "words from a PackedStringArray")
	var shifted = store.call("kotlin_shift", [Vector3(1, 0, 0), Vector3(0, 1, 0)], Vector3(0, 0, 2))
	_check(shifted is Array and shifted == [Vector3(1, 0, 2), Vector3(0, 1, 2)], "H", "kotlin_shift answered %s" % str(shifted))
	_check(store.call("kotlin_shades") == [Color(1, 0, 0, 1), Color(0, 0, 1, 0.5)], "H", "kotlin_shades answered %s" % str(store.call("kotlin_shades")))

func _refuse_wrong_kind() -> void:
	var before := _probe()
	var answer = store.call("kotlin_add", Vector3(1, 2, 3), Vector2(0, 0))
	var after := _probe()
	_check(answer == null, "E", "a Vector3 for a Vector2 parameter answered %s" % str(answer))
	_check(_value(after, "err_invalid_argument=") - _value(before, "err_invalid_argument=") == 1.0, "E",
		"the refusal did not count as invalid argument: %s" % after)

func _probe() -> String:
	return KotlinScript.new().probe_state()

func _value(state: String, key: String) -> float:
	var index := state.find(key)
	if index < 0:
		return -1.0
	return float(state.substr(index + key.length()).split(" ")[0])

func _finish() -> void:
	print("MATH_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "math_probe", failures)

func _check(condition: bool, case: String, detail: String) -> void:
	if not condition:
		failures += 1
		print("MATH_FAIL ", case, ": ", detail)
