extends SceneTree

const SOURCE := "res://scripts/kotlin_file_dictionary_types.kt"

func _initialize() -> void:
	_probe.call_deferred()

func _trusted_metadata(copy: Node, source: String, target: String) -> bool:
	# Full-object serialization only accepts script metadata at a real res:// path.
	var fixture := load(SOURCE) as Script
	if fixture == null:
		return false
	var script_keys := Dictionary({}, TYPE_OBJECT, &"Node", fixture, TYPE_OBJECT, &"Node", fixture)
	var object_values: Dictionary[String, Resource] = {"live": Resource.new()}
	var classes := Dictionary({}, TYPE_OBJECT, &"Node3D", null, TYPE_OBJECT, &"Resource", null)
	var writer := FileAccess.open(source, FileAccess.WRITE)
	if writer == null:
		return false
	writer.store_var(script_keys, true)
	writer.store_var("script-tail")
	writer.store_var(object_values)
	writer.store_var("id-tail")
	writer.store_var(classes, true)
	var node := Node3D.new()
	node.position = Vector3(1, 2, 3)
	var nodes: Dictionary[String, Node3D] = {"saved": node}
	writer.store_var(nodes, true)
	var asset := Resource.new()
	asset.resource_name = "compound key resource"
	var array_key: Array[Resource] = [asset, null]
	var dict_key: Dictionary[String, Resource] = {"asset": asset, "nil": null}
	var scripted_array := Array([], TYPE_OBJECT, &"Node", fixture)
	var scripted_dict := Dictionary({}, TYPE_STRING, &"", null, TYPE_OBJECT, &"Node", fixture)
	var object_key: Dictionary[Resource, String] = {asset: "object", null: "empty"}
	var scripted_key := Dictionary({}, TYPE_OBJECT, &"Node", fixture, TYPE_STRING, &"", null)
	writer.store_var({array_key: "array", dict_key: "dict", object_key: "object",
		[scripted_array, scripted_dict, scripted_key]: "schema"}, true)
	writer.close()
	node.free()
	if not copy.call("trusted_metadata", source, target):
		print("FILE_METADATA_BOUNDARY binding=false")
		return false
	var reader := FileAccess.open(target, FileAccess.READ)
	if reader == null:
		return false
	var observed := reader.get_var(true) as Dictionary
	var restored := reader.get_var(true) as Dictionary
	var saved := restored.get("saved") as Node3D
	var kept := saved != null and saved.position == Vector3(1, 2, 3) and restored.get_typed_value_class_name() == &"Node3D"
	if saved:
		saved.free()
	var scripted := reader.get_var(true) as Dictionary
	var ids := reader.get_var() as Dictionary
	var encoded := ids.get("live") as EncodedObjectAsID
	kept = kept and scripted.get_typed_key_script() == fixture and scripted.get_typed_value_script() == fixture \
		and encoded != null and encoded.get_object_id() == object_values["live"].get_instance_id()
	if reader.get_position() >= reader.get_length():
		reader.close()
		return false
	var compound := reader.get_var(true) as Dictionary
	var array_key_out := compound.find_key("array") as Array
	var dict_key_out := compound.find_key("dict") as Dictionary
	var object_key_out := compound.find_key("object") as Dictionary
	var schema_key_out := compound.find_key("schema") as Array
	kept = kept and array_key_out.size() == 2 and array_key_out.get_typed_class_name() == &"Resource" \
		and array_key_out[0] is Resource and array_key_out[0].resource_name == "compound key resource" \
		and compound.get([array_key_out[0], null]) == "array" and dict_key_out.get_typed_value_class_name() == &"Resource" \
		and dict_key_out.asset is Resource and dict_key_out.asset.resource_name == "compound key resource" \
		and compound.get({"asset": dict_key_out.asset, "nil": null}) == "dict" and schema_key_out.size() == 3 \
		and schema_key_out[0].get_typed_script() == fixture and schema_key_out[1].get_typed_value_script() == fixture \
		and schema_key_out[2].get_typed_key_script() == fixture and object_key_out.get_typed_key_class_name() == &"Resource" \
		and object_key_out.get(null) == "empty" and object_key_out.find_key("object") is Resource \
		and object_key_out.find_key("object").resource_name == "compound key resource"
	kept = kept and reader.get_position() == reader.get_length()
	reader.close()
	return kept and observed.is_empty() and observed.get_typed_key_class_name() == &"Node3D" \
		and observed.get_typed_value_class_name() == &"Resource"

func _borrowed_compound_keys(copy: Node, path: String) -> bool:
	var node := Node3D.new()
	var id := node.get_instance_id()
	var stored: bool = copy.call("store_borrowed_compound_keys", node, path)
	var freed := not is_instance_id_valid(id)
	if not freed:
		node.free()
	var input := FileAccess.open(path, FileAccess.READ)
	if input == null:
		return false
	var value := input.get_var() as Dictionary
	var array := value.find_key("array") as Array
	var dictionary := value.find_key("dictionary") as Dictionary
	var array_object := array[0] as EncodedObjectAsID if array.size() == 2 else null
	var dictionary_object := dictionary.find_key("borrowed") as EncodedObjectAsID
	var ids := array_object != null and dictionary_object != null \
		and array_object.get_object_id() == id and dictionary_object.get_object_id() == id
	var consumed := input.get_position() == input.get_length()
	input.close()
	var roundtrip := path + "-roundtrip"
	var copied: bool = copy.call("copy_borrowed_compound_ids", path, roundtrip)
	var exact := copied and FileAccess.get_file_as_bytes(path) == FileAccess.get_file_as_bytes(roundtrip)
	var cleaned := DirAccess.remove_absolute(path) == OK and DirAccess.remove_absolute(roundtrip) == OK
	print("FILE_BORROWED_COMPOUND stored=", stored, " ids=", ids, " freed=", freed,
		" consumed=", consumed, " cleaned=", cleaned, " kotlin_readback=", copied, " exact=", exact)
	return stored and ids and freed and consumed and cleaned and copied and exact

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
	var children: Dictionary[String, Dictionary] = {"child": integers}
	var handles: Dictionary[RID, RID] = {rid_from_int64(37): rid_from_int64(73)}
	var object_values: Dictionary[String, Resource] = {"nil": null}
	var object_keys: Dictionary[Node, int] = {}
	var scripted_keys := Dictionary({}, TYPE_OBJECT, &"Node", script, TYPE_INT, &"", null)
	var signals: Dictionary[String, Signal] = {}
	writer.store_var([integers, empty, {"nested": floats, "dict": children, "handles": handles,
		"nil_key": {null: "nil"}, "object": object_values, "object_keys": object_keys, "scripted_keys": scripted_keys, "signals": signals}, key_only, value_only])
	writer.close()
	var copied: bool = copy.call("copy_dictionary", source, target)
	if not copied:
		copy.free()
		DirAccess.remove_absolute(source)
		if FileAccess.file_exists(target):
			DirAccess.remove_absolute(target)
		print("FILE_DICTIONARY_TYPES_RESULT failures=1 copy=false")
		quit(1)
		return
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
			var metadata: Dictionary = value[2]
			nested = nested and metadata.nil_key.get(null) == "nil" and metadata.dict.get_typed_value_builtin() == TYPE_DICTIONARY \
				and metadata.handles.get_typed_key_builtin() == TYPE_RID and metadata.handles.get(rid_from_int64(37)) == rid_from_int64(73) \
				and metadata.object.get_typed_value_class_name() == &"EncodedObjectAsID" and metadata.object.has("nil") \
				and metadata.object_keys.get_typed_key_class_name() == &"EncodedObjectAsID" \
				and metadata.scripted_keys.get_typed_key_class_name() == &"EncodedObjectAsID" and metadata.scripted_keys.get_typed_key_script() == null \
				and metadata.signals.get_typed_value_builtin() == TYPE_SIGNAL
			partial = keys.get_typed_key_builtin() == TYPE_INT and keys.get_typed_value_builtin() == TYPE_NIL \
				and keys.has(-3) and keys.get(-3) == null \
				and values.get_typed_key_builtin() == TYPE_NIL and values.get_typed_value_builtin() == TYPE_INT \
				and values.get(5) == -2
		typed = typed and header.get_typed_key_builtin() == TYPE_INT and header.get_typed_value_builtin() == TYPE_STRING \
			and header.get(-7) == "example"
		reader.close()
	var trusted := copy.has_method("trusted_metadata") and _trusted_metadata(copy, source, target)
	print("FILE_METADATA_OBJECTS mode=", "CSharp" if SOURCE.ends_with(".cs") else "Kotlin", " trusted=", trusted)
	var borrowed := not copy.has_method("store_borrowed_compound_keys") or _borrowed_compound_keys(copy, target + "-borrowed")
	var source_removed := DirAccess.remove_absolute(source) == OK
	var target_removed := DirAccess.remove_absolute(target) == OK
	var reference: WeakRef = weakref(copy)
	copy.free()
	var cleanup := reference.get_ref() == null and source_removed and target_removed
	print("FILE_DICTIONARY_TYPES_SHARED copied=", copied, " typed=", typed, " empty=", empty_typed,
		" nested=", nested, " partial=", partial, " identical=", identical, " cleanup=", cleanup)
	var passed := trusted and borrowed and copied and typed and empty_typed and nested and partial and identical and cleanup
	print("FILE_DICTIONARY_TYPES_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
