extends SceneTree

const SOURCE := "res://scripts/kotlin_file_dictionary_types.kt"

func _initialize() -> void:
	_probe.call_deferred()

func _probe() -> void:
	var script := load(SOURCE) as Script
	var copy := script.new() as Node if script and script.can_instantiate() else null
	if copy == null:
		print("FILE_DICTIONARY_TYPES_RESULT failures=1 mount=false")
		quit(1)
		return
	var integers: Dictionary[int, String] = {-7: "example"}
	var empty: Dictionary[String, bool] = {}
	var floats: Dictionary[String, float] = {"value": 0.75}
	var key_only := Dictionary({-3: null}, TYPE_INT, &"", null, TYPE_NIL, &"", null)
	var value_only := Dictionary({5: -2}, TYPE_NIL, &"", null, TYPE_INT, &"", null)
	var scope := "user://file-dictionary-types-%s" % OS.get_process_id()
	var source := scope + "-source.bin"
	var target := scope + "-target.bin"
	var writer := FileAccess.open(source, FileAccess.WRITE)
	if writer == null:
		copy.free()
		print("FILE_DICTIONARY_TYPES_RESULT failures=1 fixture=false")
		quit(1)
		return
	writer.store_var(integers)
	writer.store_var([integers, empty, {"nested": floats}, key_only, value_only])
	writer.close()
	var copied: bool = copy.call("copy_dictionary", source, target)
	var original := FileAccess.get_file_as_bytes(source)
	var identical := not original.is_empty() and original == FileAccess.get_file_as_bytes(target)
	var reader := FileAccess.open(target, FileAccess.READ)
	var typed := false
	var empty_typed := false
	var nested := false
	var partial := false
	if reader != null:
		var header := reader.get_var() as Dictionary
		var value := reader.get_var() as Array
		if value.size() == 5:
			var num := value[0] as Dictionary
			var none := value[1] as Dictionary
			var child := (value[2] as Dictionary).get("nested") as Dictionary
			var keys := value[3] as Dictionary
			var values := value[4] as Dictionary
			typed = num.get_typed_key_builtin() == TYPE_INT and num.get_typed_value_builtin() == TYPE_STRING \
				and num.get(-7) == "example"
			empty_typed = none.get_typed_key_builtin() == TYPE_STRING and none.get_typed_value_builtin() == TYPE_BOOL \
				and none.is_empty()
			nested = child.get_typed_key_builtin() == TYPE_STRING and child.get_typed_value_builtin() == TYPE_FLOAT \
				and child.get("value") == 0.75
			partial = keys.get_typed_key_builtin() == TYPE_INT and keys.get_typed_value_builtin() == TYPE_NIL \
				and keys.has(-3) and keys.get(-3) == null \
				and values.get_typed_key_builtin() == TYPE_NIL and values.get_typed_value_builtin() == TYPE_INT \
				and values.get(5) == -2
		typed = typed and header.get_typed_key_builtin() == TYPE_INT and header.get_typed_value_builtin() == TYPE_STRING \
			and header.get(-7) == "example"
		reader.close()
	var source_removed := DirAccess.remove_absolute(source) == OK
	var target_removed := DirAccess.remove_absolute(target) == OK
	var reference: WeakRef = weakref(copy)
	copy.free()
	var cleanup := reference.get_ref() == null and source_removed and target_removed
	print("FILE_DICTIONARY_TYPES_SHARED copied=", copied, " typed=", typed, " empty=", empty_typed,
		" nested=", nested, " partial=", partial, " identical=", identical, " cleanup=", cleanup)
	var passed := copied and typed and empty_typed and nested and partial and identical and cleanup
	print("FILE_DICTIONARY_TYPES_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
