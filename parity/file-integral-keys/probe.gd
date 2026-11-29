extends SceneTree

const SOURCE := "res://scripts/kotlin_file_integral_keys.kt"
const PAIR := Vector2i(-2147483648, 2147483647)
const TRIPLE := Vector3i(-1, 2, -3)
const QUAD := Vector4i(4, -5, 6, -7)
const RECTANGLE := Rect2i(Vector2i(-8, 9), Vector2i(10, 11))

func _initialize() -> void:
	_probe.call_deferred()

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
	writer.store_var({true: "bool", 1: "int", PAIR: "pair", TRIPLE: "triple", QUAD: "quad",
		RECTANGLE: "rectangle", "bools": bools, "nested": [nested]})
	writer.close()
	var copied: bool = copy.call("copy_dictionary", source, target)
	var original := FileAccess.get_file_as_bytes(source)
	var identical := not original.is_empty() and original == FileAccess.get_file_as_bytes(target)
	var reader := FileAccess.open(target, FileAccess.READ)
	var scalars := false
	var geometry := false
	var tags := false
	if reader != null:
		var value := reader.get_var() as Dictionary
		scalars = value.size() == 8 and value.get(true) == "bool" and value.get(1) == "int"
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
		reader.close()
	var source_removed := DirAccess.remove_absolute(source) == OK
	var target_removed := DirAccess.remove_absolute(target) == OK
	var reference: WeakRef = weakref(copy)
	copy.free()
	var cleanup := reference.get_ref() == null and source_removed and target_removed
	print("FILE_INTEGRAL_KEYS_SHARED copied=", copied, " scalars=", scalars, " geometry=", geometry,
		" tags=", tags, " identical=", identical, " cleanup=", cleanup)
	var passed := copied and scalars and geometry and tags and identical and cleanup
	print("FILE_INTEGRAL_KEYS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
