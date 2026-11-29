extends SceneTree

const SOURCE := "res://scripts/kotlin_file_integral_keys.kt"
const PAIR := Vector2i(-2147483648, 2147483647)
const TRIPLE := Vector3i(-1, 2, -3)
const QUAD := Vector4i(4, -5, 6, -7)
const RECTANGLE := Rect2i(Vector2i(-8, 9), Vector2i(10, 11))
const FRACTIONAL_RECT := Rect2(-2.5, 3.25, 6.5, 4.25)

func _initialize() -> void:
	_probe.call_deferred()

func _math_keys() -> Dictionary:
	var basis := Basis(Vector3(1.25, 0.5, 0.0), Vector3(0.0, 2.5, 0.25), Vector3(0.5, -0.125, 3.0))
	var v4 := Vector4(-1.125, 0.25, 2.5, 4.0)
	return {
		Vector2(0.1, -2.25): "v2", Vector3(3.5, -4.25, 5.125): "v3", v4: "v4",
		FRACTIONAL_RECT: "rect", Color(1.5, -0.25, 0.125, 0.5): "color",
		Quaternion(0.125, 0.25, -0.5, 0.875): "quat", Plane(0.25, 1.0, -0.5, 2.75): "plane",
		AABB(Vector3(1.5, -2.5, 3.5), Vector3(4.25, 5.5, 6.75)): "aabb",
		Transform2D(Vector2(1.5, 0.125), Vector2(-0.5, 2.0), Vector2(3.25, 4.75)): "t2",
		basis: "basis", Transform3D(basis, Vector3(1.5, 2.25, -3.75)): "t3",
		Projection(v4, Vector4(1.0, 2.0, 3.0, 4.0), Vector4(5.0, 6.0, 7.0, 8.0), Vector4(9.0, 10.0, 11.0, 12.0)): "projection"
	}

func _verify_refusal(copy: Node, path: String) -> bool:
	var refused: bool = copy.call("rejects_duplicate_math_keys", path)
	var output := FileAccess.open(path, FileAccess.READ)
	if output == null:
		return false
	var preserved: bool = output.get_var() == {Vector2(1.25, 2.5): "initial"} \
		and output.get_position() == output.get_length()
	output.close()
	var removed := DirAccess.remove_absolute(path) == OK
	print("FILE_MATH_KEYS_KOTLIN refused=", refused, " preserved=", preserved, " cleaned=", removed)
	return refused and preserved and removed

func _probe() -> void:
	var script := load(SOURCE) as Script
	var copy := script.new() as Node if script and script.can_instantiate() else null
	if copy == null:
		print("FILE_INTEGRAL_KEYS_RESULT failures=1 mount=false")
		quit(1)
		return
	var bools: Dictionary[bool, Vector3i] = {false: TRIPLE}
	var nested: Dictionary[Rect2i, Vector4i] = {RECTANGLE: QUAD}
	var scope := "user://file-integral-keys-%s" % OS.get_process_id()
	var source := scope + "-source.bin"
	var target := scope + "-target.bin"
	var writer := FileAccess.open(source, FileAccess.WRITE)
	if writer == null:
		copy.free()
		print("FILE_INTEGRAL_KEYS_RESULT failures=1 fixture=false")
		quit(1)
		return
	var negative_zero := PackedByteArray([0, 0, 0, 128]).decode_float(0)
	var payload_nan := PackedByteArray([1, 0, 192, 127]).decode_float(0)
	var floating := _math_keys()
	var float_typed: Dictionary[Vector2, Rect2] = {
		Vector2(negative_zero, 4.5): FRACTIONAL_RECT, Vector2(payload_nan, 7.0): FRACTIONAL_RECT
	}
	writer.store_var({true: "bool", 1: "int", PAIR: "pair", TRIPLE: "triple", QUAD: "quad",
		RECTANGLE: "rectangle", "bools": bools, "nested": [nested], "floating": floating, "float_typed": float_typed})
	writer.close()
	var copied: bool = copy.call("copy_dictionary", source, target)
	var original := FileAccess.get_file_as_bytes(source)
	var identical := not original.is_empty() and original == FileAccess.get_file_as_bytes(target)
	var reader := FileAccess.open(target, FileAccess.READ)
	var scalars := false
	var geometry := false
	var tags := false
	var math := false
	if reader != null:
		var value := reader.get_var() as Dictionary
		scalars = value.size() == 10 and value.get(true) == "bool" and value.get(1) == "int"
		geometry = value.get(PAIR) == "pair" and value.get(TRIPLE) == "triple" \
			and value.get(QUAD) == "quad" and value.get(RECTANGLE) == "rectangle"
		var typed_bools := value.get("bools", {}) as Dictionary
		var list := value.get("nested", []) as Array
		if list.size() == 1:
			var typed_rectangle := list[0] as Dictionary
			tags = typed_bools.get_typed_key_builtin() == TYPE_BOOL \
				and typed_bools.get_typed_value_builtin() == TYPE_VECTOR3I and typed_bools.get(false) == TRIPLE \
				and typed_rectangle.get_typed_key_builtin() == TYPE_RECT2I \
				and typed_rectangle.get_typed_value_builtin() == TYPE_VECTOR4I and typed_rectangle.get(RECTANGLE) == QUAD
		var math_returned := value.get("floating", {}) as Dictionary
		var typed_returned := value.get("float_typed", {}) as Dictionary
		math = math_returned.size() == 12 and math_returned == floating \
			and typed_returned.get_typed_key_builtin() == TYPE_VECTOR2 and typed_returned.get_typed_value_builtin() == TYPE_RECT2 \
			and typed_returned.get(Vector2(0.0, 4.5)) == FRACTIONAL_RECT \
			and typed_returned.get(Vector2(NAN, 7.0)) == FRACTIONAL_RECT
		reader.close()
	var refused := true
	if SOURCE.get_extension() == "kt":
		refused = _verify_refusal(copy, scope + "-collision.bin")
	var source_removed := DirAccess.remove_absolute(source) == OK
	var target_removed := DirAccess.remove_absolute(target) == OK
	var reference: WeakRef = weakref(copy)
	copy.free()
	var cleanup := reference.get_ref() == null and source_removed and target_removed
	print("FILE_INTEGRAL_KEYS_SHARED copied=", copied, " scalars=", scalars, " geometry=", geometry,
		" tags=", tags, " math=", math, " identical=", identical, " cleanup=", cleanup)
	var passed := copied and scalars and geometry and tags and math and identical and cleanup and refused
	print("FILE_INTEGRAL_KEYS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
