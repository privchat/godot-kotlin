extends SceneTree

const SOURCE := "res://scripts/kotlin_file_dictionary_keys.kt"
const MIN_KEY := -9223372036854775807 - 1
const MAX_KEY := 9223372036854775807

func _initialize() -> void:
	_probe.call_deferred()

func _kotlin_refusals(copy: Node, path: String) -> bool:
	var stored: bool = copy.call("rejects_key_writes", path)
	var reader := FileAccess.open(path, FileAccess.READ)
	if reader == null:
		return false
	var written := reader.get_var() as Dictionary
	var stable: bool = written == {-1: "negative", "1": "text", [1, 2]: "array", {"a": 1, "b": 2}: "dictionary"} \
		and (written.find_key("array") as Array).get_typed_builtin() == TYPE_INT \
		and (written.find_key("dictionary") as Dictionary).get_typed_value_builtin() == TYPE_INT \
		and reader.get_position() == reader.get_length()
	reader.close()
	var writer := FileAccess.open(path, FileAccess.WRITE)
	if writer == null:
		return false
	writer.store_var({[{StringName("x".repeat(1025)): 1}]: "oversized dictionary key text"})
	writer.store_var("compound")
	writer.store_var({[NAN]: "non-reflexive"})
	writer.store_var("nan")
	var too_large := []
	too_large.resize(257)
	writer.store_var({too_large: "oversized"})
	writer.store_var("oversize")
	writer.store_var({{"x": [{"inner": NAN}]}: "nonreflexive nested dictionary inside Array"})
	writer.store_var("dictionary_nested")
	writer.store_var({{"x": ["x".repeat(1025)]}: "oversized array text"})
	writer.store_var("dictionary_text")
	writer.close()
	var read_refused: bool = copy.call("rejects_key_reads", path)
	var cleaned := DirAccess.remove_absolute(path) == OK
	print("FILE_DICTIONARY_KEYS_KOTLIN write_refused=", stored, " stable=", stable, " read_refused=", read_refused,
		" cleaned=", cleaned)
	return stored and stable and read_refused and cleaned

func _probe() -> void:
	var script := load(SOURCE) as Script
	var copy := script.new() as Node if script and script.can_instantiate() else null
	if copy == null:
		print("FILE_DICTIONARY_KEYS_RESULT failures=1 mount=false")
		quit(1)
		return
	var path := "user://file-dictionary-keys-%s" % OS.get_process_id()
	var source := path + "-source.bin"
	var target := path + "-target.bin"
	var writer := FileAccess.open(source, FileAccess.WRITE)
	if writer == null:
		copy.free()
		print("FILE_DICTIONARY_KEYS_RESULT failures=1 fixture=false")
		quit(1)
		return
	var negative_zero := PackedByteArray([0, 0, 0, 128]).decode_float(0)
	var payload_nan := PackedByteArray([1, 0, 0, 0, 0, 0, 248, 127]).decode_double(0)
	var floats: Dictionary[float, String] = {
		1.0000000000000002: "precision", negative_zero: "zero", payload_nan: "nan",
		INF: "positive", -INF: "negative",
	}
	var inner: Array[int] = [9]
	var typed_key: Array[int] = [3, 4]
	var array_keys: Dictionary[Array, String] = {
		[1, "雪", inner, PackedInt32Array([2])]: "ordered", typed_key: "typed",
		[1, null]: "integer", [1.0, null]: "float", [negative_zero]: "zero",
		["id"]: "text", [&"id"]: "name",
	}
	var first: Dictionary[String, int] = {"a": 1, "b": 2}
	var reverse := {"b": 2, "a": 1}
	var nil_key := {"v": null}
	var false_key := {"v": false}
	var array_of_dictionaries: Array[Dictionary] = [first]
	var forward_array := [first]
	var reverse_array := [reverse]
	var nil_array := [nil_key]
	var false_array := [false_key]
	array_keys[array_of_dictionaries] = "forward_dict"
	array_keys[reverse_array] = "reverse_dict"
	array_keys[nil_array] = "nil_dict"
	array_keys[false_array] = "false_dict"
	var nested_array: Array[int] = [7, 8]
	var array_value: Dictionary[String, Array] = {"array": nested_array}
	var nested_forward := {"child": first}
	var nested_reverse := {"child": reverse}
	var nested_nil := {"child": nil_key}
	var nested_false := {"child": false_key}
	var integer_inner: Dictionary[int, String] = {1: "integer", -2: "negative"}
	var mixed_inner := {true: "boolean", 1: "integer", "1": "text"}
	var float_inner: Dictionary[float, String] = {negative_zero: "zero", INF: "infinite", 3.125: "exact"}
	var vector_inner: Dictionary[Vector2, String] = {Vector2(1.25, -2.5): "vector"}
	var path_inner: Dictionary[NodePath, String] = {NodePath("Root/Child:origin"): "path"}
	var name_inner: Dictionary[StringName, String] = {&"雪": "name"}
	var nested_key_inner := {["tag", 4]: "array", {2: "two"}: "dictionary", PackedInt32Array([3, 5]): "packed", null: "nil"}
	var nan_inner: Dictionary[float, String] = {payload_nan: "nan"}
	var rid_inner: Dictionary[RID, RID] = {rid_from_int64(37): rid_from_int64(73)}
	var rid_array: Array[RID] = [rid_from_int64(37), rid_from_int64(73)]
	array_keys[rid_array] = "rid_array"
	var empty_signals: Array[Signal] = []
	var empty_callbacks: Dictionary[Callable, Signal] = {}
	array_keys[empty_signals] = "empty_signals"
	var watched := Node.new()
	var arrived := Signal(watched, &"ready")
	var leaving := Signal(watched, &"tree_exiting")
	var signal_array: Array[Signal] = [arrived, leaving]
	var signal_dict: Dictionary[Signal, Signal] = {arrived: leaving}
	array_keys[signal_array] = "signal_array"
	var null_callable_array: Array[Callable] = [Callable()]
	var null_callable_dict: Dictionary[Callable, Callable] = {Callable(): Callable()}
	array_keys[null_callable_array] = "empty_callable_array"
	var dictionary_keys: Dictionary[Dictionary, String] = {
		null_callable_dict: "empty_callable_dict",
		signal_dict: "signal_dict",
		empty_callbacks: "empty_callbacks",
		rid_inner: "rid_inner",
		nan_inner: "nan_inner",
		name_inner: "name_inner", nested_key_inner: "compound_inner",
		float_inner: "float_inner", vector_inner: "vector_inner", path_inner: "path_inner",
		integer_inner: "typed_inner", mixed_inner: "mixed_inner",
		first: "first", reverse: "reverse", nil_key: "nil", false_key: "false", {"zero": negative_zero}: "zero",
		array_value: "array_value", nested_forward: "nested_forward", nested_reverse: "nested_reverse",
		nested_nil: "nested_nil", nested_false: "nested_false", {"mixed": array_of_dictionaries}: "mixed_value"
	}
	var typed_inner_keys := [
		Vector2(1.25, -2.5), Vector2i(-1, 2), Vector3(1, 2, 3), Rect2(1, 2, 3, 4),
		Color(0.25, 0.5, 0.75, 1), Vector3i(-1, 2, 3), Vector4(1, 2, 3, 4),
		Vector4i(-1, 2, 3, 4), Rect2i(-1, 2, 3, 4), Quaternion(0.25, -0.5, 0.75, 1),
		Plane(1, 2, -3, 4), AABB(Vector3(1, 2, 3), Vector3(4, 5, 6)),
		Transform2D(Vector2(1, 2), Vector2(3, 4), Vector2(5, 6)),
		Basis(Vector3(1, 2, 3), Vector3(4, 5, 6), Vector3(7, 8, 9)),
		Transform3D(Basis.IDENTITY, Vector3(-1, 2, 3)),
		Projection(Vector4(1, 2, 3, 4), Vector4(5, 6, 7, 8), Vector4(9, 10, 11, 12), Vector4(13, 14, 15, 16)),
		PackedByteArray([0, 255]), PackedInt32Array([-2, 3]), PackedInt64Array([MIN_KEY, MAX_KEY]),
		PackedFloat32Array([-0.0, 3.125]), PackedFloat64Array([payload_nan, 1.0000000000000002]),
		PackedStringArray(["雪", ""]), PackedVector2Array([Vector2(1, 2)]),
		PackedVector3Array([Vector3(1, 2, 3)]), PackedVector4Array([Vector4(1, 2, 3, 4)]),
		PackedColorArray([Color(0.25, 0.5, 0.75, 1)]),
	]
	var typed_inner_probes: Array[Dictionary] = []
	for index in range(typed_inner_keys.size()):
		var key: Variant = typed_inner_keys[index]
		var typed := Dictionary({}, typeof(key), &"", null, TYPE_INT, &"", null)
		typed[key] = index
		typed_inner_probes.append(typed)
		dictionary_keys[typed] = "typed_family_%d" % index
	writer.store_var({MIN_KEY: "min", MAX_KEY: "max", 7: "integer", 7.0: "decimal", "7": "text", 0: null,
		negative_zero: null, "floats": floats, "nested": [{-9: "inside", "packed": PackedByteArray([0, 255])}],
		"array_keys": array_keys, "dictionary_keys": dictionary_keys})
	writer.close()
	var copied: bool = copy.call("copy_dictionary", source, target)
	var original := FileAccess.get_file_as_bytes(source)
	var identical := not original.is_empty() and original == FileAccess.get_file_as_bytes(target)
	var reader := FileAccess.open(target, FileAccess.READ)
	var width := false
	var disjoint := false
	var nested := false
	var nil := false
	var floating := false
	var arrays := false
	var dictionaries := false
	var containers := false
	var mixed := false
	if reader != null:
		var value := reader.get_var() as Dictionary
		width = value.get(MIN_KEY) == "min" and value.get(MAX_KEY) == "max"
		disjoint = value.get(7) == "integer" and value.get(7.0) == "decimal" and value.get("7") == "text"
		nil = value.has(0) and value.get(0) == null and value.has(0.0) and value.get(0.0) == null
		var actual_floats := value.get("floats", {}) as Dictionary
		floating = actual_floats.get_typed_key_builtin() == TYPE_FLOAT and actual_floats.get_typed_value_builtin() == TYPE_STRING \
			and actual_floats.size() == 5 and actual_floats.get(1.0000000000000002) == "precision" \
			and actual_floats.get(0.0) == "zero" and actual_floats.get(negative_zero) == "zero" \
			and actual_floats.get(NAN) == "nan" and actual_floats.get(INF) == "positive" and actual_floats.get(-INF) == "negative"
		var actual_arrays := value.get("array_keys", {}) as Dictionary
		var actual_typed := actual_arrays.find_key("typed") as Array
		var actual_ordered := actual_arrays.find_key("ordered") as Array
		arrays = actual_arrays.get_typed_key_builtin() == TYPE_ARRAY \
			and actual_arrays.get_typed_value_builtin() == TYPE_STRING and actual_arrays.size() == 15 \
			and actual_arrays.get([1, "雪", [9], PackedInt32Array([2])]) == "ordered" \
			and actual_ordered.size() == 4 and (actual_ordered[2] as Array).get_typed_builtin() == TYPE_INT \
			and actual_typed.get_typed_builtin() == TYPE_INT and actual_arrays.get([3, 4]) == "typed" \
			and actual_arrays.get([1, null]) == "integer" and actual_arrays.get([1.0, null]) == "float" \
			and actual_arrays.get([0.0]) == "zero" and actual_arrays.get(["id"]) == "text" \
			and actual_arrays.get([&"id"]) == "name"
		var actual_dictionaries := value.get("dictionary_keys", {}) as Dictionary
		var actual_first := actual_dictionaries.find_key("first") as Dictionary
		var actual_reverse := actual_dictionaries.find_key("reverse") as Dictionary
		dictionaries = actual_dictionaries.get_typed_key_builtin() == TYPE_DICTIONARY \
			and actual_dictionaries.get_typed_value_builtin() == TYPE_STRING and actual_dictionaries.size() == 23 + typed_inner_probes.size() \
			and first == reverse and hash(first) != hash(reverse) and actual_dictionaries.get(first) == "first" \
			and actual_dictionaries.get(reverse) == "reverse" and actual_first.keys() == ["a", "b"] \
			and actual_reverse.keys() == ["b", "a"] and actual_first.get_typed_key_builtin() == TYPE_STRING \
			and actual_first.get_typed_value_builtin() == TYPE_INT and hash(nil_key) == hash(false_key) \
			and actual_dictionaries.get(nil_key) == "nil" and actual_dictionaries.get(false_key) == "false" \
			and actual_dictionaries.get({"zero": 0.0}) == "zero"
		for index in range(typed_inner_probes.size()):
			var expected := typed_inner_probes[index]
			var label := "typed_family_%d" % index
			var actual := actual_dictionaries.find_key(label) as Dictionary
			dictionaries = dictionaries and actual_dictionaries.get(expected) == label \
				and actual.size() == 1 and actual.get_typed_key_builtin() == typeof(typed_inner_keys[index]) \
				and actual.get_typed_value_builtin() == TYPE_INT and actual.get(typed_inner_keys[index]) == index
		var returned_array := actual_dictionaries.find_key("array_value") as Dictionary
		var returned_integer := actual_dictionaries.find_key("typed_inner") as Dictionary
		var returned_nested := actual_dictionaries.find_key("nested_forward") as Dictionary
		var child_dict := returned_nested.get("child", {}) as Dictionary
		containers = actual_dictionaries.get({"array": [7, 8]}) == "array_value" \
			and returned_array.get_typed_value_builtin() == TYPE_ARRAY \
			and (returned_array.get("array", []) as Array).get_typed_builtin() == TYPE_INT \
			and actual_dictionaries.get(nested_forward) == "nested_forward" \
			and actual_dictionaries.get(nested_reverse) == "nested_reverse" \
			and actual_dictionaries.get(integer_inner) == "typed_inner" \
			and returned_integer.get_typed_key_builtin() == TYPE_INT and returned_integer.keys() == [1, -2] \
			and actual_dictionaries.get(mixed_inner) == "mixed_inner" \
			and actual_dictionaries.get(float_inner) == "float_inner" \
			and actual_dictionaries.get(vector_inner) == "vector_inner" \
			and actual_dictionaries.get(path_inner) == "path_inner" \
			and actual_arrays.get(null_callable_array) == "empty_callable_array" \
			and (actual_arrays.find_key("empty_callable_array") as Array).get_typed_builtin() == TYPE_CALLABLE \
			and actual_dictionaries.get(null_callable_dict) == "empty_callable_dict" \
			and (actual_dictionaries.find_key("empty_callable_dict") as Dictionary).get_typed_value_builtin() == TYPE_CALLABLE \
			and actual_dictionaries.get(signal_dict) == "signal_dict" \
			and (actual_dictionaries.find_key("signal_dict") as Dictionary).get(arrived) == leaving \
			and actual_arrays.get(signal_array) == "signal_array" \
			and (actual_arrays.find_key("signal_array") as Array).get_typed_builtin() == TYPE_SIGNAL \
			and actual_dictionaries.get(empty_callbacks) == "empty_callbacks" \
			and (actual_dictionaries.find_key("empty_callbacks") as Dictionary).get_typed_key_builtin() == TYPE_CALLABLE \
			and (actual_dictionaries.find_key("empty_callbacks") as Dictionary).get_typed_value_builtin() == TYPE_SIGNAL \
			and actual_arrays.get(empty_signals) == "empty_signals" \
			and (actual_arrays.find_key("empty_signals") as Array).get_typed_builtin() == TYPE_SIGNAL \
			and actual_dictionaries.get(rid_inner) == "rid_inner" \
			and (actual_dictionaries.find_key("rid_inner") as Dictionary).get_typed_key_builtin() == TYPE_RID \
			and (actual_dictionaries.find_key("rid_inner") as Dictionary).get_typed_value_builtin() == TYPE_RID \
			and actual_arrays.get(rid_array) == "rid_array" \
			and (actual_arrays.find_key("rid_array") as Array).get_typed_builtin() == TYPE_RID \
			and actual_dictionaries.get({NAN: "nan"}) == "nan_inner" \
			and actual_dictionaries.get(name_inner) == "name_inner" \
			and actual_dictionaries.get(nested_key_inner) == "compound_inner" \
			and child_dict.get_typed_key_builtin() == TYPE_STRING and child_dict.get_typed_value_builtin() == TYPE_INT \
			and hash(nested_nil) == hash(nested_false) and actual_dictionaries.get(nested_nil) == "nested_nil" \
			and actual_dictionaries.get(nested_false) == "nested_false"
		var actual_mixed_array := actual_arrays.find_key("forward_dict") as Array
		var actual_mixed_value := actual_dictionaries.find_key("mixed_value") as Dictionary
		var mixed_children := actual_mixed_value.get("mixed", []) as Array
		mixed = hash(forward_array) != hash(reverse_array) and hash(nil_array) == hash(false_array) \
			and actual_mixed_array.get_typed_builtin() == TYPE_DICTIONARY \
			and actual_mixed_array.size() == 1 and (actual_mixed_array[0] as Dictionary).get_typed_value_builtin() == TYPE_INT \
			and actual_arrays.get(forward_array) == "forward_dict" and actual_arrays.get(reverse_array) == "reverse_dict" \
			and actual_arrays.get(nil_array) == "nil_dict" and actual_arrays.get(false_array) == "false_dict" \
			and actual_dictionaries.get({"mixed": forward_array}) == "mixed_value" \
			and mixed_children.get_typed_builtin() == TYPE_DICTIONARY
		var children := value.get("nested", []) as Array
		if children.size() == 1:
			var child := children[0] as Dictionary
			nested = child.get(-9) == "inside" and typeof(child.get("packed")) == TYPE_PACKED_BYTE_ARRAY \
				and child.get("packed") == PackedByteArray([0, 255])
		reader.close()
	var refused := true
	if not "--shared" in OS.get_cmdline_user_args():
		refused = _kotlin_refusals(copy, path + "-refusal.bin")
	watched.free()
	var source_removed := DirAccess.remove_absolute(source) == OK
	var target_removed := DirAccess.remove_absolute(target) == OK
	var reference: WeakRef = weakref(copy)
	copy.free()
	var cleanup := reference.get_ref() == null and source_removed and target_removed
	print("FILE_DICTIONARY_KEYS_SHARED copied=", copied, " width=", width, " disjoint=", disjoint,
		" nested=", nested, " nil=", nil, " float=", floating, " arrays=", arrays, " dictionaries=", dictionaries, " containers=", containers, " mixed=", mixed, " identical=", identical, " cleanup=", cleanup)
	var passed := copied and width and disjoint and nested and nil and floating and arrays and dictionaries and containers and mixed and identical and cleanup and refused
	print("FILE_DICTIONARY_KEYS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
