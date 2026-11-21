extends Node2D

# P5-318 — matrix 1.10 (container API: Array<T>/Dictionary as method boundary types) parity, run in BOTH the Kotlin
# project and the official C# reference project by parity/csharp_reference.py, which swaps
# res://scripts/container_meta_store.kt -> res://scripts/ContainerMetaStore.cs and compares every CONTAINER_META line.
# The channel is the engine's real method-metadata path (Script.get_script_method_list / Callable.get_argument_count)
# and real dispatch (Object.call); nothing here reads a language-private ledger. A GDScript twin is declared in this
# same file for each operation, so the engine's own native language anchors the round-trip and the published shape.
#
# Cells that must hold in BOTH languages increment `failures`: a List<Long>/List<String> parameter and a List<Long>/
# Map<String,Long> return publish Variant type ARRAY(28)/DICTIONARY(27) with hint=PROPERTY_HINT_NONE(0) and an empty
# hint_string, no VARARG flag, and the element values round-trip (sum/scale/total/tally, the empty container included);
# the name-keyed Callable answers the published arity. Kotlin publishes the container type code but no element hint at
# the method boundary (KotlinScriptMethods.kt:214-219, 262-269); C# hardcodes the same hint=0/"" for every method
# arg/return (ScriptMethodsGenerator.cs:359-376, MarshalUtils.cs:81-84) and bare-wraps an incoming untyped GDScript
# array, coercing each element on access (VariantUtils.ConvertToArray<T>, Array.cs:1188-1193), so the values agree.
#
# What differs (printed as data, never asserted as a shared pass/fail): the per-argument/return usage bits, and the
# declared SOURCE type — Kotlin takes List<T>/Map<K,V> directly, while C# silently drops a List<T> method
# (ConvertManagedTypeToMarshalType has no List case, MarshalUtils.cs:88-249; HasGodotCompatibleSignature drops the whole
# method, ExtensionMethods.cs:338-344) and must use Godot.Collections.Array<T>/Dictionary<K,V>. That direct-List
# capability is Kotlin-only; it is a source-level fact recorded in the matrix, not a runtime cell here (a dropped C#
# method has no handle to call). The GDScript twin uses the untyped boundary shape both script languages publish.
#
# Every shared call succeeds on BOTH sides (C# accepts the untyped incoming array), so none needs the func() isolation
# the method-metadata driver used for its C#-only refusals. Dictionary answers are projected per key, never str()'d as
# a whole, because the engine's hash order is not stable across languages.

var failures := 0
var holder = null
var store_res = null

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("CONTAINER_META_FAIL ", detail)

func _method(list: Array, name: String) -> Variant:
	for entry in list:
		if str(entry["name"]) == name:
			return entry
	return null

func twin_sum(items: Array) -> int:
	var total := 0
	for item in items:
		total += int(item)
	return total

func twin_scale(items: Array, factor: int) -> Array:
	var out := []
	for item in items:
		out.append(int(item) * factor)
	return out

func twin_total(values: Dictionary) -> int:
	var total := 0
	for key in values:
		total += int(values[key])
	return total

func twin_tally(items: Array) -> Dictionary:
	var out := {}
	for item in items:
		var key := str(item)
		out[key] = int(out.get(key, 0)) + 1
	return out

func _ready() -> void:
	print("CONTAINER_META_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	store_res = load("res://scripts/container_meta_store.kt")
	holder = Node2D.new()
	holder.name = "Holder"
	holder.set_script(store_res)
	add_child(holder)
	_state()
	_sum()
	_scale()
	_total()
	_tally()
	_int32_dictionary_keys()
	_uint32_dictionary_keys()
	_double_array_rows()
	_int8_dictionary_keys()
	_uint8_dictionary_keys()
	_int16_dictionary_keys()
	_uint16_dictionary_keys()
	_enum_key_rows()
	_enum_key_double_rows()
	_enum_key_text_rows()
	_enum_key_int32_rows()
	_enum_key_uint32_rows()
	_enum_key_int16_rows()
	_enum_key_uint16_rows()
	_enum_key_int8_rows()
	_enum_key_uint8_rows()
	_arity()
	_hints()
	_usage()
	_twin_types()
	print("CONTAINER_META_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "container_meta_probe", failures)

# --- 1.10 the identity witness: a declared property still reads its String beside the container methods (shared) ----
func _state() -> void:
	var answer = holder.call("kotlin_state")
	_check(str(answer) == "script=ContainerMetaStore label=containermeta",
		"kotlin_state()=%s want=script=ContainerMetaStore label=containermeta" % str(answer))
	print("CONTAINER_META_STATE call=", answer)

# --- 1.10 List<Long> in, Long out: ARRAY parameter type code + the element sum round-trip (shared) ------------------
func _sum() -> void:
	var entry = _method(store_res.get_script_method_list(), "kotlin_sum")
	_check(entry != null, "kotlin_sum is missing from the Script method list")
	var answer = holder.call("kotlin_sum", [1, 2, 3])
	var empty = holder.call("kotlin_sum", [])
	_check(int(answer) == 6, "kotlin_sum([1,2,3])=%s want=6" % str(answer))
	_check(int(empty) == 0, "kotlin_sum([])=%s want=0" % str(empty))
	_check(twin_sum([1, 2, 3]) == 6, "twin_sum([1,2,3])=%s want=6" % str(twin_sum([1, 2, 3])))
	if entry != null:
		_check(int(entry["args"].size()) == 1, "kotlin_sum args=%s want=1" % str(entry["args"].size()))
		_check(int(entry["args"][0]["type"]) == TYPE_ARRAY, "kotlin_sum arg type=%s want=ARRAY" % str(entry["args"][0]["type"]))
		_check(int(entry["return"]["type"]) == TYPE_INT, "kotlin_sum return type=%s want=INT" % str(entry["return"]["type"]))
		_check((int(entry["flags"]) & METHOD_FLAG_VARARG) == 0, "kotlin_sum carries the vararg flag: %s" % str(entry))
		print("CONTAINER_META_SUM arg_type=", entry["args"][0]["type"], " arg_hint=", entry["args"][0]["hint"],
			" ret_type=", entry["return"]["type"], " ret_hint=", entry["return"]["hint"], " flags=", entry["flags"],
			" call=", answer, " empty=", empty, " twin=", twin_sum([1, 2, 3]))

# --- 1.10 List<Long> in and out + an INT factor: ARRAY/INT args, ARRAY return, element scale round-trip (shared) -----
func _scale() -> void:
	var entry = _method(store_res.get_script_method_list(), "kotlin_scale")
	_check(entry != null, "kotlin_scale is missing from the Script method list")
	var answer = holder.call("kotlin_scale", [1, 2, 3], 2)
	var empty = holder.call("kotlin_scale", [], 2)
	_check(typeof(answer) == TYPE_ARRAY and answer.size() == 3 and int(answer[0]) == 2 and int(answer[1]) == 4 and int(answer[2]) == 6,
		"kotlin_scale([1,2,3],2)=%s want=[2, 4, 6]" % str(answer))
	_check(typeof(empty) == TYPE_ARRAY and empty.size() == 0, "kotlin_scale([],2)=%s want=[]" % str(empty))
	var twin = twin_scale([1, 2, 3], 2)
	_check(twin.size() == 3 and int(twin[0]) == 2 and int(twin[1]) == 4 and int(twin[2]) == 6,
		"twin_scale([1,2,3],2)=%s want=[2, 4, 6]" % str(twin))
	if entry != null:
		_check(int(entry["args"].size()) == 2, "kotlin_scale args=%s want=2" % str(entry["args"].size()))
		_check(int(entry["args"][0]["type"]) == TYPE_ARRAY, "kotlin_scale arg0 type=%s want=ARRAY" % str(entry["args"][0]["type"]))
		_check(int(entry["args"][1]["type"]) == TYPE_INT, "kotlin_scale arg1 type=%s want=INT" % str(entry["args"][1]["type"]))
		_check(int(entry["return"]["type"]) == TYPE_ARRAY, "kotlin_scale return type=%s want=ARRAY" % str(entry["return"]["type"]))
		_check((int(entry["flags"]) & METHOD_FLAG_VARARG) == 0, "kotlin_scale carries the vararg flag: %s" % str(entry))
		print("CONTAINER_META_SCALE arg0_type=", entry["args"][0]["type"], " arg0_hint=", entry["args"][0]["hint"],
			" arg1_type=", entry["args"][1]["type"], " ret_type=", entry["return"]["type"], " ret_hint=", entry["return"]["hint"],
			" flags=", entry["flags"], " call=", answer, " empty=", empty, " twin=", twin)

# --- 1.10 Map<String,Long> in, Long out: DICTIONARY parameter type code + the value sum round-trip (shared) ----------
func _total() -> void:
	var entry = _method(store_res.get_script_method_list(), "kotlin_total")
	_check(entry != null, "kotlin_total is missing from the Script method list")
	var answer = holder.call("kotlin_total", {"hp": 30, "mp": 12})
	var empty = holder.call("kotlin_total", {})
	_check(int(answer) == 42, "kotlin_total({hp:30,mp:12})=%s want=42" % str(answer))
	_check(int(empty) == 0, "kotlin_total({})=%s want=0" % str(empty))
	_check(twin_total({"hp": 30, "mp": 12}) == 42, "twin_total({hp:30,mp:12})=%s want=42" % str(twin_total({"hp": 30, "mp": 12})))
	if entry != null:
		_check(int(entry["args"].size()) == 1, "kotlin_total args=%s want=1" % str(entry["args"].size()))
		_check(int(entry["args"][0]["type"]) == TYPE_DICTIONARY, "kotlin_total arg type=%s want=DICTIONARY" % str(entry["args"][0]["type"]))
		_check(int(entry["return"]["type"]) == TYPE_INT, "kotlin_total return type=%s want=INT" % str(entry["return"]["type"]))
		_check((int(entry["flags"]) & METHOD_FLAG_VARARG) == 0, "kotlin_total carries the vararg flag: %s" % str(entry))
		print("CONTAINER_META_TOTAL arg_type=", entry["args"][0]["type"], " arg_hint=", entry["args"][0]["hint"],
			" ret_type=", entry["return"]["type"], " ret_hint=", entry["return"]["hint"], " flags=", entry["flags"],
			" call=", answer, " empty=", empty, " twin=", twin_total({"hp": 30, "mp": 12}))

# --- 1.10 List<String> in, Map<String,Long> out: ARRAY arg, DICTIONARY return, per-key count round-trip (shared) -----
func _tally() -> void:
	var entry = _method(store_res.get_script_method_list(), "kotlin_tally")
	_check(entry != null, "kotlin_tally is missing from the Script method list")
	var answer = holder.call("kotlin_tally", ["a", "b", "a", "c", "a", "b"])
	var empty = holder.call("kotlin_tally", [])
	_check(typeof(answer) == TYPE_DICTIONARY and answer.size() == 3 and int(answer["a"]) == 3 and int(answer["b"]) == 2 and int(answer["c"]) == 1,
		"kotlin_tally([a,b,a,c,a,b]) size=%s a=%s b=%s c=%s want=3/3/2/1" % [str(answer.size()), str(answer.get("a")), str(answer.get("b")), str(answer.get("c"))])
	_check(typeof(empty) == TYPE_DICTIONARY and empty.size() == 0, "kotlin_tally([]) size=%s want=0" % str(empty.size()))
	var twin = twin_tally(["a", "b", "a", "c", "a", "b"])
	_check(twin.size() == 3 and int(twin["a"]) == 3 and int(twin["b"]) == 2 and int(twin["c"]) == 1,
		"twin_tally size=%s a=%s b=%s c=%s want=3/3/2/1" % [str(twin.size()), str(twin.get("a")), str(twin.get("b")), str(twin.get("c"))])
	if entry != null:
		_check(int(entry["args"].size()) == 1, "kotlin_tally args=%s want=1" % str(entry["args"].size()))
		_check(int(entry["args"][0]["type"]) == TYPE_ARRAY, "kotlin_tally arg type=%s want=ARRAY" % str(entry["args"][0]["type"]))
		_check(int(entry["return"]["type"]) == TYPE_DICTIONARY, "kotlin_tally return type=%s want=DICTIONARY" % str(entry["return"]["type"]))
		_check((int(entry["flags"]) & METHOD_FLAG_VARARG) == 0, "kotlin_tally carries the vararg flag: %s" % str(entry))
		print("CONTAINER_META_TALLY arg_type=", entry["args"][0]["type"], " arg_hint=", entry["args"][0]["hint"],
			" ret_type=", entry["return"]["type"], " ret_hint=", entry["return"]["hint"], " flags=", entry["flags"],
			" call_size=", answer.size(), " a=", answer["a"], " b=", answer["b"], " c=", answer["c"],
			" empty_size=", empty.size(), " twin_size=", twin.size())

func _int32_dictionary_keys() -> void:
	var entry = _method(store_res.get_script_method_list(), "kotlin_int32_dictionary_keys")
	var metadata: bool = entry != null and entry["args"].size() == 1 \
		and entry["args"][0]["type"] == TYPE_DICTIONARY and entry["return"]["type"] == TYPE_DICTIONARY
	var source: Dictionary[int, Array] = {-2147483648: [9007199254740993, -9223372036854775807 - 1], 2147483647: []}
	var expected := {-2147483648: [-9223372036854775807 - 1, 9007199254740993], 2147483647: []}
	var answer: Variant = holder.call("kotlin_int32_dictionary_keys", source)
	var empty: Variant = holder.call("kotlin_int32_dictionary_keys", {})
	var values: bool = answer is Dictionary and answer == expected and empty is Dictionary and empty.is_empty()
	source[-2147483648][0] = 0
	var detached: bool = values and answer == expected
	_check(metadata and values and detached, "Int32 dictionary keys lost method types, exact values or isolation")
	print("CONTAINER_META_INT32_KEYS metadata=", metadata, " values=", values, " detached=", detached)

func _uint32_dictionary_keys() -> void:
	var entry = _method(store_res.get_script_method_list(), "kotlin_uint32_dictionary_keys")
	var metadata: bool = entry != null and entry["args"].size() == 1 \
		and entry["args"][0]["type"] == TYPE_DICTIONARY and entry["return"]["type"] == TYPE_DICTIONARY
	var source: Dictionary[int, Array] = {2147483648: [9007199254740993, -9223372036854775807 - 1], 4294967295: [], 0: [0]}
	var expected := {2147483648: [-9223372036854775807 - 1, 9007199254740993], 4294967295: [], 0: [0]}
	var answer: Variant = holder.call("kotlin_uint32_dictionary_keys", source)
	var empty: Variant = holder.call("kotlin_uint32_dictionary_keys", {})
	var values: bool = answer is Dictionary and answer == expected and empty is Dictionary and empty.is_empty()
	source[2147483648][0] = 0
	var detached: bool = values and answer == expected
	_check(metadata and values and detached, "UInt32 dictionary keys lost method types, exact values or isolation")
	print("CONTAINER_META_UINT32_KEYS metadata=", metadata, " values=", values, " detached=", detached)

func _double_array_rows() -> void:
	var entry = _method(store_res.get_script_method_list(), "kotlin_double_array_rows")
	var metadata: bool = entry != null and entry["args"].size() == 1 \
		and entry["args"][0]["type"] == TYPE_ARRAY and entry["return"]["type"] == TYPE_ARRAY
	var source: Array[Array] = [[0.10000000000000002, -2.2250738585072014e-308, 9.876543210987653e150], []]
	var expected := [[9.876543210987653e150, -2.2250738585072014e-308, 0.10000000000000002], []]
	var answer: Variant = holder.call("kotlin_double_array_rows", source)
	var empty: Variant = holder.call("kotlin_double_array_rows", [])
	var values: bool = answer is Array and answer == expected and empty is Array and empty.is_empty()
	source[0][0] = 0.0
	var detached: bool = values and answer == expected
	_check(metadata and values and detached, "Double array rows lost method types, exact values or isolation")
	print("CONTAINER_META_DOUBLE_ARRAY_ROWS metadata=", metadata, " values=", values, " detached=", detached)

func _int8_dictionary_keys() -> void:
	var entry = _method(store_res.get_script_method_list(), "kotlin_int8_dictionary_keys")
	var metadata: bool = entry != null and entry["args"].size() == 1 \
		and entry["args"][0]["type"] == TYPE_DICTIONARY and entry["return"]["type"] == TYPE_DICTIONARY
	var source: Dictionary[int, Array] = {-128: [9007199254740993, -9223372036854775807 - 1], 127: []}
	var expected := {-128: [-9223372036854775807 - 1, 9007199254740993], 127: []}
	var answer: Variant = holder.call("kotlin_int8_dictionary_keys", source)
	var empty: Variant = holder.call("kotlin_int8_dictionary_keys", {})
	var values: bool = answer is Dictionary and answer == expected and empty is Dictionary and empty.is_empty()
	source[-128][0] = 0
	var detached: bool = values and answer == expected
	_check(metadata and values and detached, "Int8 dictionary keys lost method types, exact values or isolation")
	print("CONTAINER_META_INT8_KEYS metadata=", metadata, " values=", values, " detached=", detached)

func _uint8_dictionary_keys() -> void:
	var entry = _method(store_res.get_script_method_list(), "kotlin_uint8_dictionary_keys")
	var metadata: bool = entry != null and entry["args"].size() == 1 \
		and entry["args"][0]["type"] == TYPE_DICTIONARY and entry["return"]["type"] == TYPE_DICTIONARY
	var source: Dictionary[int, Array] = {128: [9007199254740993, -9223372036854775807 - 1], 255: [], 0: [0]}
	var expected := {128: [-9223372036854775807 - 1, 9007199254740993], 255: [], 0: [0]}
	var answer: Variant = holder.call("kotlin_uint8_dictionary_keys", source)
	var empty: Variant = holder.call("kotlin_uint8_dictionary_keys", {})
	var values: bool = answer is Dictionary and answer == expected and empty is Dictionary and empty.is_empty()
	source[128][0] = 0
	var detached: bool = values and answer == expected
	_check(metadata and values and detached, "UInt8 dictionary keys lost method types, exact values or isolation")
	print("CONTAINER_META_UINT8_KEYS metadata=", metadata, " values=", values, " detached=", detached)

func _int16_dictionary_keys() -> void:
	var entry = _method(store_res.get_script_method_list(), "kotlin_int16_dictionary_keys")
	var metadata: bool = entry != null and entry["args"].size() == 1 \
		and entry["args"][0]["type"] == TYPE_DICTIONARY and entry["return"]["type"] == TYPE_DICTIONARY
	var source: Dictionary[int, Array] = {-32768: [9007199254740993, -9223372036854775807 - 1], 32767: []}
	var expected := {-32768: [-9223372036854775807 - 1, 9007199254740993], 32767: []}
	var answer: Variant = holder.call("kotlin_int16_dictionary_keys", source)
	var empty: Variant = holder.call("kotlin_int16_dictionary_keys", {})
	var values: bool = answer is Dictionary and answer == expected and empty is Dictionary and empty.is_empty()
	source[-32768][0] = 0
	var detached: bool = values and answer == expected
	_check(metadata and values and detached, "Int16 dictionary keys lost method types, exact values or isolation")
	print("CONTAINER_META_INT16_KEYS metadata=", metadata, " values=", values, " detached=", detached)

func _uint16_dictionary_keys() -> void:
	var entry = _method(store_res.get_script_method_list(), "kotlin_uint16_dictionary_keys")
	var metadata: bool = entry != null and entry["args"].size() == 1 \
		and entry["args"][0]["type"] == TYPE_DICTIONARY and entry["return"]["type"] == TYPE_DICTIONARY
	var source: Dictionary[int, Array] = {32768: [9007199254740993, -9223372036854775807 - 1], 65535: [], 0: [0]}
	var expected := {32768: [-9223372036854775807 - 1, 9007199254740993], 65535: [], 0: [0]}
	var answer: Variant = holder.call("kotlin_uint16_dictionary_keys", source)
	var empty: Variant = holder.call("kotlin_uint16_dictionary_keys", {})
	var values: bool = answer is Dictionary and answer == expected and empty is Dictionary and empty.is_empty()
	source[32768][0] = 0
	var detached: bool = values and answer == expected
	_check(metadata and values and detached, "UInt16 dictionary keys lost method types, exact values or isolation")
	print("CONTAINER_META_UINT16_KEYS metadata=", metadata, " values=", values, " detached=", detached)

func _enum_key_rows() -> void:
	var entry = _method(store_res.get_script_method_list(), "kotlin_enum_key_rows")
	var metadata: bool = entry != null and entry["args"].size() == 1 \
		and entry["args"][0]["type"] == TYPE_DICTIONARY and entry["return"]["type"] == TYPE_DICTIONARY
	var source: Dictionary[int, Array] = {ERR_BUSY: [9007199254740993, -9223372036854775807 - 1], ERR_UNAVAILABLE: []}
	var expected := source.duplicate(true)
	var answer = holder.call("kotlin_enum_key_rows", source)
	var empty = holder.call("kotlin_enum_key_rows", {})
	var values: bool = answer is Dictionary and answer == expected and empty is Dictionary and empty.is_empty()
	source[ERR_BUSY][0] = 0
	var detached: bool = values and answer == expected
	_check(metadata and values and detached, "generated enum-key rows lost the method type or row contents")
	print("CONTAINER_META_ENUM_KEY_ROWS metadata=", metadata, " values=", values, " detached=", detached)

func _enum_key_double_rows() -> void:
	var entry = _method(store_res.get_script_method_list(), "kotlin_enum_key_double_rows")
	var metadata: bool = entry != null and entry["args"].size() == 1 \
		and entry["args"][0]["type"] == TYPE_DICTIONARY and entry["return"]["type"] == TYPE_DICTIONARY
	var source: Dictionary[int, Array] = {ERR_BUSY: [0.125, 1.0000000000000002, -16.5], ERR_UNAVAILABLE: []}
	var expected := {ERR_BUSY: [-16.5, 1.0000000000000002, 0.125], ERR_UNAVAILABLE: []}
	var default_exact: bool = holder.get("enumDoubleRows") == {ERR_UNAVAILABLE: [0.125]}
	holder.set("enumDoubleRows", source)
	var property: bool = default_exact and holder.get("enumDoubleRows") == source
	var answer: Variant = holder.call("kotlin_enum_key_double_rows", source)
	var empty: Variant = holder.call("kotlin_enum_key_double_rows", {})
	var values: bool = answer is Dictionary and answer == expected and empty is Dictionary and empty.is_empty()
	source[ERR_BUSY][0] = -1.0
	var detached: bool = values and answer == expected
	_check(metadata and property and values and detached, "Double enum-key rows lost metadata, property values or input isolation")
	print("CONTAINER_META_ENUM_KEY_DOUBLE_ROWS metadata=", metadata, " property=", property, " values=", values,
		" detached=", detached)

func _enum_key_text_rows() -> void:
	var entry = _method(store_res.get_script_method_list(), "kotlin_enum_key_text_rows")
	var metadata: bool = entry != null and entry["args"].size() == 1 \
		and entry["args"][0]["type"] == TYPE_DICTIONARY and entry["return"]["type"] == TYPE_DICTIONARY
	var source: Dictionary[int, Array] = {ERR_BUSY: ["", "雪🎮", "quoted:\n"], ERR_UNAVAILABLE: []}
	var expected := {ERR_BUSY: ["quoted:\n", "雪🎮", ""], ERR_UNAVAILABLE: []}
	var answer: Variant = holder.call("kotlin_enum_key_text_rows", source)
	var empty: Variant = holder.call("kotlin_enum_key_text_rows", {})
	var values: bool = answer is Dictionary and answer == expected and empty is Dictionary and empty.is_empty()
	source[ERR_BUSY][0] = "changed source"
	var detached: bool = values and answer == expected
	_check(metadata and values and detached, "enum-key string rows lost method types, content or isolation")
	print("CONTAINER_META_ENUM_KEY_TEXT_ROWS metadata=", metadata, " values=", values, " detached=", detached)

func _enum_key_int32_rows() -> void:
	var entry = _method(store_res.get_script_method_list(), "kotlin_enum_key_int32_rows")
	var metadata: bool = entry != null and entry["args"].size() == 1 \
		and entry["args"][0]["type"] == TYPE_DICTIONARY and entry["return"]["type"] == TYPE_DICTIONARY
	var source: Dictionary[int, Array] = {ERR_BUSY: [-2147483648, 0, 2147483647], ERR_UNAVAILABLE: []}
	var expected := {ERR_BUSY: [2147483647, 0, -2147483648], ERR_UNAVAILABLE: []}
	var answer: Variant = holder.call("kotlin_enum_key_int32_rows", source)
	var empty: Variant = holder.call("kotlin_enum_key_int32_rows", {})
	var values: bool = answer is Dictionary and answer == expected and empty is Dictionary and empty.is_empty()
	source[ERR_BUSY][0] = 1
	var detached: bool = values and answer == expected
	_check(metadata and values and detached, "enum-key Int32 rows lost method types, content or isolation")
	print("CONTAINER_META_ENUM_KEY_INT32_ROWS metadata=", metadata, " values=", values, " detached=", detached)

func _enum_key_uint32_rows() -> void:
	var entry = _method(store_res.get_script_method_list(), "kotlin_enum_key_uint32_rows")
	var metadata: bool = entry != null and entry["args"].size() == 1 \
		and entry["args"][0]["type"] == TYPE_DICTIONARY and entry["return"]["type"] == TYPE_DICTIONARY
	var source: Dictionary[int, Array] = {ERR_BUSY: [0, 2147483648, 4294967295], ERR_UNAVAILABLE: []}
	var expected := {ERR_BUSY: [4294967295, 2147483648, 0], ERR_UNAVAILABLE: []}
	var answer: Variant = holder.call("kotlin_enum_key_uint32_rows", source)
	var empty: Variant = holder.call("kotlin_enum_key_uint32_rows", {})
	var values: bool = answer is Dictionary and answer == expected and empty is Dictionary and empty.is_empty()
	source[ERR_BUSY][0] = 1
	var detached: bool = values and answer == expected
	_check(metadata and values and detached, "enum-key UInt32 rows lost method types, content or isolation")
	print("CONTAINER_META_ENUM_KEY_UINT32_ROWS metadata=", metadata, " values=", values, " detached=", detached)

func _enum_key_int16_rows() -> void:
	var entry = _method(store_res.get_script_method_list(), "kotlin_enum_key_int16_rows")
	var metadata: bool = entry != null and entry["args"].size() == 1 \
		and entry["args"][0]["type"] == TYPE_DICTIONARY and entry["return"]["type"] == TYPE_DICTIONARY
	var source: Dictionary[int, Array] = {ERR_BUSY: [-32768, 0, 32767], ERR_UNAVAILABLE: []}
	var expected := {ERR_BUSY: [32767, 0, -32768], ERR_UNAVAILABLE: []}
	var answer: Variant = holder.call("kotlin_enum_key_int16_rows", source)
	var empty: Variant = holder.call("kotlin_enum_key_int16_rows", {})
	var values: bool = answer is Dictionary and answer == expected and empty is Dictionary and empty.is_empty()
	source[ERR_BUSY][0] = 1
	var detached: bool = values and answer == expected
	_check(metadata and values and detached, "enum-key Int16 rows lost method types, content or isolation")
	print("CONTAINER_META_ENUM_KEY_INT16_ROWS metadata=", metadata, " values=", values, " detached=", detached)

func _enum_key_uint16_rows() -> void:
	var entry = _method(store_res.get_script_method_list(), "kotlin_enum_key_uint16_rows")
	var metadata: bool = entry != null and entry["args"].size() == 1 \
		and entry["args"][0]["type"] == TYPE_DICTIONARY and entry["return"]["type"] == TYPE_DICTIONARY
	var source: Dictionary[int, Array] = {ERR_BUSY: [0, 32768, 65535], ERR_UNAVAILABLE: []}
	var expected := {ERR_BUSY: [65535, 32768, 0], ERR_UNAVAILABLE: []}
	var answer: Variant = holder.call("kotlin_enum_key_uint16_rows", source)
	var empty: Variant = holder.call("kotlin_enum_key_uint16_rows", {})
	var values: bool = answer is Dictionary and answer == expected and empty is Dictionary and empty.is_empty()
	source[ERR_BUSY][0] = 1
	var detached: bool = values and answer == expected
	_check(metadata and values and detached, "enum-key UInt16 rows lost method types, content or isolation")
	print("CONTAINER_META_ENUM_KEY_UINT16_ROWS metadata=", metadata, " values=", values, " detached=", detached)

func _enum_key_int8_rows() -> void:
	var entry = _method(store_res.get_script_method_list(), "kotlin_enum_key_int8_rows")
	var metadata: bool = entry != null and entry["args"].size() == 1 \
		and entry["args"][0]["type"] == TYPE_DICTIONARY and entry["return"]["type"] == TYPE_DICTIONARY
	var source: Dictionary[int, Array] = {ERR_BUSY: [-128, 0, 127], ERR_UNAVAILABLE: []}
	var expected := {ERR_BUSY: [127, 0, -128], ERR_UNAVAILABLE: []}
	var answer: Variant = holder.call("kotlin_enum_key_int8_rows", source)
	var empty: Variant = holder.call("kotlin_enum_key_int8_rows", {})
	var values: bool = answer is Dictionary and answer == expected and empty is Dictionary and empty.is_empty()
	source[ERR_BUSY][0] = 1
	var detached: bool = values and answer == expected
	_check(metadata and values and detached, "enum-key Int8 rows lost method types, content or isolation")
	print("CONTAINER_META_ENUM_KEY_INT8_ROWS metadata=", metadata, " values=", values, " detached=", detached)

func _enum_key_uint8_rows() -> void:
	var entry = _method(store_res.get_script_method_list(), "kotlin_enum_key_uint8_rows")
	var metadata: bool = entry != null and entry["args"].size() == 1 \
		and entry["args"][0]["type"] == TYPE_DICTIONARY and entry["return"]["type"] == TYPE_DICTIONARY
	var source: Dictionary[int, Array] = {ERR_BUSY: [0, 128, 255], ERR_UNAVAILABLE: []}
	var expected := {ERR_BUSY: [255, 128, 0], ERR_UNAVAILABLE: []}
	var answer: Variant = holder.call("kotlin_enum_key_uint8_rows", source)
	var empty: Variant = holder.call("kotlin_enum_key_uint8_rows", {})
	var values: bool = answer is Dictionary and answer == expected and empty is Dictionary and empty.is_empty()
	source[ERR_BUSY][0] = 1
	var detached: bool = values and answer == expected
	_check(metadata and values and detached, "enum-key UInt8 rows lost method types, content or isolation")
	print("CONTAINER_META_ENUM_KEY_UINT8_ROWS metadata=", metadata, " values=", values, " detached=", detached)

# --- 1.10 the name-keyed Callable answers the published arity of the two-argument container method (shared) ---------
func _arity() -> void:
	var arity := Callable(holder, "kotlin_scale").get_argument_count()
	_check(arity == 2, "kotlin_scale name-keyed arity=%s want=2" % str(arity))
	print("CONTAINER_META_ARITY scale=", arity)

# --- 1.10 every container arg/return publishes hint=NONE and an empty hint_string in BOTH languages (shared) --------
func _hints() -> void:
	var list = store_res.get_script_method_list()
	var all_none := true
	var all_empty := true
	for name in ["kotlin_sum", "kotlin_scale", "kotlin_total", "kotlin_tally"]:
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
	_check(all_none, "a container arg/return publishes a non-NONE hint")
	_check(all_empty, "a container arg/return publishes a non-empty hint_string")
	print("CONTAINER_META_HINTS hint_none=", all_none, " hint_string_empty=", all_empty)

# --- 1.10 the per-argument/return usage bits are recorded as data (Kotlin argument.usage vs C# propUsage) -----------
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
	var sum_e = _method(list, "kotlin_sum")
	var scale_e = _method(list, "kotlin_scale")
	var total_e = _method(list, "kotlin_total")
	var tally_e = _method(list, "kotlin_tally")
	print("CONTAINER_META_USAGE sum_arg=", _arg_usage(sum_e, 0), " scale_arg0=", _arg_usage(scale_e, 0),
		" scale_arg1=", _arg_usage(scale_e, 1), " total_arg=", _arg_usage(total_e, 0), " tally_arg=", _arg_usage(tally_e, 0),
		" sum_ret=", _ret_usage(sum_e), " scale_ret=", _ret_usage(scale_e), " total_ret=", _ret_usage(total_e),
		" tally_ret=", _ret_usage(tally_e))

# --- 1.10 the GDScript twin's own published type/hint anchors the native boundary shape (data, identical both runs) -
func _type_hint(entry: Variant, index: int) -> String:
	if entry == null or int(entry["args"].size()) <= index:
		return "-1/-1"
	return "%d/%d" % [int(entry["args"][index]["type"]), int(entry["args"][index]["hint"])]

func _twin_types() -> void:
	var list = get_script().get_script_method_list()
	print("CONTAINER_META_TWIN_TYPES sum_arg=", _type_hint(_method(list, "twin_sum"), 0),
		" scale_arg0=", _type_hint(_method(list, "twin_scale"), 0),
		" total_arg=", _type_hint(_method(list, "twin_total"), 0),
		" tally_arg=", _type_hint(_method(list, "twin_tally"), 0))