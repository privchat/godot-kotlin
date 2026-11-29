extends SceneTree

const SOURCE := "res://scripts/kotlin_stream_packet_variants.kt"

func _initialize() -> void:
	_probe.call_deferred()

func _matches(value: Variant, empty: Variant) -> bool:
	if typeof(value) != TYPE_DICTIONARY or typeof(empty) != TYPE_PACKED_STRING_ARRAY:
		return false
	var map := value as Dictionary
	var typed := map.get("typed", {}) as Dictionary
	var floats := map.get("floats", {}) as Dictionary
	var math := map.get("math", {}) as Dictionary
	var packed := map.get("packed", {}) as Dictionary
	var arrays := map.get("arrays", {}) as Dictionary
	var array_key := arrays.find_key("typed key") as Array
	var dictionaries := map.get("dictionaries", {}) as Dictionary
	var dict_key := dictionaries.find_key("forward") as Dictionary
	var nested_key := dictionaries.find_key("nested") as Dictionary
	var nested_rows := nested_key.get("rows", []) as Array
	var mixed_arrays := map.get("mixed_arrays", {}) as Dictionary
	var mixed_key := mixed_arrays.find_key("typed dictionary") as Array
	var named_paths := map.get("named_paths", {}) as Dictionary
	var path_key := named_paths.find_key("path") as Array
	var keys: Dictionary = map.get("object_keys", {})
	var key_pair := keys.size() == 2 and keys.values().has("first") and keys.values().has("second")
	for key in keys:
		key_pair = key_pair and key is EncodedObjectAsID and key.get_object_id() == map.expect_id
	var ids: Dictionary = map.get("compound_ids", {})
	var id_array := ids.find_key("array") as Array
	var id_dict := ids.find_key("dict") as Dictionary
	return key_pair and id_array.size() == 1 and id_array.get_typed_class_name() == &"EncodedObjectAsID" \
		and id_dict.get_typed_value_class_name() == &"EncodedObjectAsID" and id_dict.live is EncodedObjectAsID \
		and id_array[0] is EncodedObjectAsID and id_array[0].get_object_id() == map.expect_id \
		and id_dict.live.get_object_id() == map.expect_id and typeof(map.get("bytes")) == TYPE_PACKED_BYTE_ARRAY and map.get("bytes") == PackedByteArray([0, 255]) \
		and typed.get_typed_key_builtin() == TYPE_INT and typed.get_typed_value_builtin() == TYPE_STRING \
		and map.get("idkeys", {}).get_typed_key_builtin() == TYPE_RID \
		and map.get("idkeys", {}).get(rid_from_int64(37)) == rid_from_int64(73) \
		and map.get("classes", {}).get_typed_value_class_name() == &"EncodedObjectAsID" \
		and map.get("classes", {}).has("null") and map.get("classes", {}).get("live") is EncodedObjectAsID \
		and map.classes.live.get_object_id() == map.expect_id and typed.get(-7) == "payload" and empty.is_empty() \
		and floats.get_typed_key_builtin() == TYPE_FLOAT and floats.get_typed_value_builtin() == TYPE_STRING \
		and floats.get(0.0) == "negative zero" and floats.get(NAN) == "nan payload" \
		and math.get_typed_key_builtin() == TYPE_VECTOR2 and math.get_typed_value_builtin() == TYPE_RECT2 \
		and math.get(Vector2(0.0, -0.25)) == Rect2(0.5, -1.25, 2.5, 3.75) \
		and packed.get_typed_key_builtin() == TYPE_PACKED_INT64_ARRAY \
		and packed.get_typed_value_builtin() == TYPE_PACKED_STRING_ARRAY \
		and packed.get(PackedInt64Array([9223372036854775807])) == PackedStringArray(["β"]) \
		and arrays.get_typed_key_builtin() == TYPE_ARRAY and arrays.get_typed_value_builtin() == TYPE_STRING \
		and array_key.get_typed_builtin() == TYPE_INT and arrays.get([9, 7]) == "typed key" \
		and dictionaries.get_typed_key_builtin() == TYPE_DICTIONARY and dictionaries.get_typed_value_builtin() == TYPE_STRING \
		and dict_key.get_typed_value_builtin() == TYPE_INT and dictionaries.get({"a": 1, "b": 2}) == "forward" \
		and dictionaries.get({"b": 2, "a": 1}) == "reverse" \
		and dictionaries.get({"rows": [3, 5], "child": {"a": 1, "b": 2}}) == "nested" \
		and nested_rows.get_typed_builtin() == TYPE_INT \
		and (nested_key.get("child", {}) as Dictionary).get_typed_value_builtin() == TYPE_INT \
		and mixed_arrays.get([{"a": 1, "b": 2}]) == "typed dictionary" \
		and mixed_arrays.get([{"b": 2, "a": 1}]) == "reverse dictionary" \
		and mixed_key.get_typed_builtin() == TYPE_DICTIONARY \
		and named_paths.get([Vector2(NAN, 0.0)]) == "math" \
		and named_paths.get([{"colours": PackedColorArray([Color.RED])}]) == "packed" \
		and path_key.get_typed_builtin() == TYPE_NODE_PATH \
		and named_paths.get([NodePath("Node/雪:field")]) == "path" \
		and named_paths.get([StringName("Node/雪:field")]) == "name" \
		and named_paths.get([{"name": StringName("Node/雪:field")}]) == "dictionary name"

func _borrowed_key_ids(value: Variant, id: int) -> bool:
	var keys := value as Dictionary
	var array := keys.find_key("array") as Array
	var dictionary := keys.find_key("dictionary") as Dictionary
	var array_id := array[0] as EncodedObjectAsID if array.size() == 2 else null
	var dictionary_id := dictionary.find_key("node") as EncodedObjectAsID
	return array_id != null and dictionary_id != null \
		and array_id.get_object_id() == id and dictionary_id.get_object_id() == id

func _borrowed_keys(copy: Node) -> bool:
	var node := Node3D.new()
	var id := node.get_instance_id()
	var stream := StreamPeerBuffer.new()
	var packet_bytes := StreamPeerBuffer.new()
	var packet := PacketPeerStream.new()
	packet.stream_peer = packet_bytes
	var written: bool = copy.call("put_borrowed_keys", node, stream, packet, packet_bytes)
	var freed := not is_instance_id_valid(id)
	if not freed:
		node.free()
	stream.seek(0)
	packet_bytes.seek(0)
	var stream_id := _borrowed_key_ids(stream.get_var(), id) and stream.get_position() == stream.get_size()
	var packet_id := packet.get_available_packet_count() == 1 and _borrowed_key_ids(packet.get_var(), id) \
		and packet.get_packet_error() == OK and packet.get_available_packet_count() == 0
	print("BORROWED_PEER_KEYS written=", written, " freed=", freed, " stream=", stream_id, " packet=", packet_id)
	return written and freed and stream_id and packet_id

func _probe() -> void:
	var script := load(SOURCE) as Script
	var copy := script.new() as Node if script and script.can_instantiate() else null
	if copy == null:
		print("STREAM_PACKET_VARIANTS_RESULT failures=1 mount=false")
		quit(1)
		return
	var typed: Dictionary[int, String] = {-7: "payload"}
	var negative_zero := PackedByteArray([0, 0, 0, 128]).decode_float(0)
	var payload_nan := PackedByteArray([1, 0, 0, 0, 0, 0, 248, 127]).decode_double(0)
	var floats: Dictionary[float, String] = {negative_zero: "negative zero", payload_nan: "nan payload"}
	var math: Dictionary[Vector2, Rect2] = {Vector2(negative_zero, -0.25): Rect2(0.5, -1.25, 2.5, 3.75)}
	var packed: Dictionary[PackedInt64Array, PackedStringArray] = {
		PackedInt64Array([9223372036854775807]): PackedStringArray(["β"])
	}
	var array_key: Array[int] = [9, 7]
	var arrays: Dictionary[Array, String] = {array_key: "typed key"}
	var dict_key: Dictionary[String, int] = {"a": 1, "b": 2}
	var nested_rows: Array[int] = [3, 5]
	var dictionaries: Dictionary[Dictionary, String] = {
		dict_key: "forward", {"b": 2, "a": 1}: "reverse", {"rows": nested_rows, "child": dict_key}: "nested"
	}
	var mixed_key: Array[Dictionary] = [dict_key]
	var mixed_arrays: Dictionary[Array, String] = {mixed_key: "typed dictionary", [{"b": 2, "a": 1}]: "reverse dictionary"}
	var path_key: Array[NodePath] = [NodePath("Node//雪:field")]
	var name := StringName("Node/雪:field")
	var named_paths: Dictionary[Array, String] = {path_key: "path", [name]: "name", [{"name": name}]: "dictionary name",
		[Vector2(NAN, -0.0)]: "math", [{"colours": PackedColorArray([Color.RED])}]: "packed"}
	var idkeys: Dictionary[RID, RID] = {rid_from_int64(37): rid_from_int64(73)}
	var live := Resource.new()
	var classes: Dictionary[String, Resource] = {"null": null, "live": live}
	var first := EncodedObjectAsID.new()
	var second := EncodedObjectAsID.new()
	first.set_object_id(live.get_instance_id())
	second.set_object_id(live.get_instance_id())
	var object_keys: Dictionary[RefCounted, String] = {first: "first", second: "second"}
	var array_id_key: Array[Resource] = [live]
	var dict_id_key: Dictionary[String, Resource] = {"live": live}
	var compound_ids := {array_id_key: "array", dict_id_key: "dict"}
	var payload := {"compound_ids": compound_ids, "object_keys": object_keys, "expect_id": live.get_instance_id(), "idkeys": idkeys, "classes": classes, "bytes": PackedByteArray([0, 255]), "typed": typed, "floats": floats,
		"math": math, "packed": packed, "arrays": arrays, "dictionaries": dictionaries, "mixed_arrays": mixed_arrays,
		"named_paths": named_paths}
	var empty := PackedStringArray()
	var stream_input := StreamPeerBuffer.new()
	var stream_output := StreamPeerBuffer.new()
	var packet_source := StreamPeerBuffer.new()
	var packet_target := StreamPeerBuffer.new()
	var packet_input := PacketPeerStream.new()
	var packet_output := PacketPeerStream.new()
	packet_input.stream_peer = packet_source
	packet_output.stream_peer = packet_target
	stream_input.put_var(payload)
	stream_input.put_var(empty)
	var seeded := packet_input.put_var(payload) == OK and packet_input.put_var(empty) == OK
	stream_input.seek(0)
	packet_source.seek(0)

	var copied: bool = copy.call("copy_variants", stream_input, stream_output, packet_input, packet_output)
	var stream_bytes := stream_input.data_array
	var packet_bytes := packet_source.data_array
	var exact := not stream_bytes.is_empty() and stream_bytes == stream_output.data_array \
		and not packet_bytes.is_empty() and packet_bytes == packet_target.data_array
	stream_output.seek(0)
	packet_target.seek(0)
	var stream_values := _matches(stream_output.get_var(), stream_output.get_var()) \
		and stream_output.get_position() == stream_output.get_size()
	var packet_values := packet_output.get_available_packet_count() == 2 \
		and _matches(packet_output.get_var(), packet_output.get_var()) \
		and packet_output.get_packet_error() == OK and packet_output.get_available_packet_count() == 0

	var borrowed := not copy.has_method("put_borrowed_keys") or _borrowed_keys(copy)
	var refs := [weakref(copy), weakref(stream_input), weakref(stream_output),
		weakref(packet_source), weakref(packet_target), weakref(packet_input), weakref(packet_output)]
	copy.free()
	packet_input.stream_peer = null
	packet_output.stream_peer = null
	stream_input = null
	stream_output = null
	packet_source = null
	packet_target = null
	packet_input = null
	packet_output = null
	if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
		var gc := Node.new()
		gc.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _frame in range(3):
			gc.call("CollectWrappers")
			await process_frame
		gc.free()
	await process_frame
	var cleanup := true
	for reference: WeakRef in refs:
		cleanup = cleanup and reference.get_ref() == null
	print("STREAM_PACKET_VARIANTS_SHARED seeded=", seeded, " copied=", copied, " exact=", exact,
		" stream=", stream_values, " packet=", packet_values, " cleanup=", cleanup)
	var passed := borrowed and seeded and copied and exact and stream_values and packet_values and cleanup
	print("STREAM_PACKET_VARIANTS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
