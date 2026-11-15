extends Node2D

# P5-319 — matrix 1.12 (枚举: enums as method boundary types) parity, run in BOTH the Kotlin project and the official
# C# reference project by parity/csharp_reference.py, which swaps res://scripts/enum_meta_store.kt ->
# res://scripts/EnumMetaStore.cs and compares every ENUM_META line. The channel is the engine's real method-metadata
# path (Script.get_script_method_list / Callable.get_argument_count) and real dispatch (Object.call); nothing here
# reads a language-private ledger. A GDScript twin is declared in this same file for each operation, so the engine's
# own native language anchors the ordinal arithmetic and the published INT shape.
#
# Cells that must hold in BOTH languages increment `failures`: a script `enum class` parameter and return publish
# Variant type INT(2) with hint=PROPERTY_HINT_NONE(0) and an empty hint_string, no VARARG flag, and the in-range
# ordinal round-trips (rank reads the ordinal, next advances it wrapping at the end); the name-keyed Callable answers
# the published arity. Kotlin crosses an enum as its ordinal INT (KotlinScriptMethods.kt enumArg:660-663 /
# returnEnum:1733); C# maps MarshalType.Enum to VariantType.Int (MarshalUtils.cs:61, :124-125) and hardcodes the same
# hint=0/"" for every method arg/return (ScriptMethodsGenerator.cs:361-375), so the boundary shape and values agree.
#
# What differs (printed as data, never asserted as a shared pass/fail): the per-argument/return usage bits and the
# class_name. Kotlin sets CLASS_IS_ENUM on an enum arg/return (methodValueUsage, KotlinScriptMethods.kt:56-61 →
# DEFAULT|CLASS_IS_ENUM = 65542) and publishes class_name="EnumMetaStore.Posture" (:216, :264); C# leaves
# propUsage=Default(6) and className=null for a non-Object type (ScriptMethodsGenerator.cs:363, :369-371). The
# out-of-range ordinal is a source-level difference, not a runtime cell: Kotlin refuses an INT outside the entry range
# (enumArg:660-663, already runtime-proven by base_probe H), C# reinterprets it without validation
# (VariantUtils.generic.cs:402-415). Every shared call here uses an in-range ordinal, so none errors on either side and
# none needs the func() isolation the method-metadata driver used for its C#-only refusals.

var failures := 0
var holder = null
var store_res = null

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("ENUM_META_FAIL ", detail)

func _method(list: Array, name: String) -> Variant:
	for entry in list:
		if str(entry["name"]) == name:
			return entry
	return null

func twin_rank(stance: int) -> int:
	return stance

func twin_next(stance: int) -> int:
	return (stance + 1) % 3

func _ready() -> void:
	print("ENUM_META_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	store_res = load("res://scripts/enum_meta_store.kt")
	holder = Node2D.new()
	holder.name = "Holder"
	holder.set_script(store_res)
	add_child(holder)
	_state()
	_rank()
	_next()
	_plain()
	_arity()
	_hints()
	_usage()
	_class_names()
	_twin_types()
	print("ENUM_META_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "enum_meta_probe", failures)

# --- 1.12 the identity witness: a declared property still reads its String beside the enum methods (shared) --------
func _state() -> void:
	var answer = holder.call("kotlin_state")
	_check(str(answer) == "script=EnumMetaStore label=enummeta",
		"kotlin_state()=%s want=script=EnumMetaStore label=enummeta" % str(answer))
	print("ENUM_META_STATE call=", answer)

# --- 1.12 Posture in, Long out: INT parameter type code + the ordinal round-trip (shared) --------------------------
func _rank() -> void:
	var entry = _method(store_res.get_script_method_list(), "kotlin_rank")
	_check(entry != null, "kotlin_rank is missing from the Script method list")
	var idle = holder.call("kotlin_rank", 0)
	var guard = holder.call("kotlin_rank", 1)
	var charge = holder.call("kotlin_rank", 2)
	_check(int(idle) == 0, "kotlin_rank(IDLE=0)=%s want=0" % str(idle))
	_check(int(guard) == 1, "kotlin_rank(GUARD=1)=%s want=1" % str(guard))
	_check(int(charge) == 2, "kotlin_rank(CHARGE=2)=%s want=2" % str(charge))
	_check(twin_rank(2) == 2, "twin_rank(2)=%s want=2" % str(twin_rank(2)))
	if entry != null:
		_check(int(entry["args"].size()) == 1, "kotlin_rank args=%s want=1" % str(entry["args"].size()))
		_check(int(entry["args"][0]["type"]) == TYPE_INT, "kotlin_rank arg type=%s want=INT" % str(entry["args"][0]["type"]))
		_check(int(entry["return"]["type"]) == TYPE_INT, "kotlin_rank return type=%s want=INT" % str(entry["return"]["type"]))
		_check((int(entry["flags"]) & METHOD_FLAG_VARARG) == 0, "kotlin_rank carries the vararg flag: %s" % str(entry))
		print("ENUM_META_RANK arg_type=", entry["args"][0]["type"], " arg_hint=", entry["args"][0]["hint"],
			" ret_type=", entry["return"]["type"], " ret_hint=", entry["return"]["hint"], " flags=", entry["flags"],
			" idle=", idle, " guard=", guard, " charge=", charge, " twin=", twin_rank(2))

# --- 1.12 Posture in and out: INT arg and INT return, the next ordinal wrapping at the end (shared) ----------------
func _next() -> void:
	var entry = _method(store_res.get_script_method_list(), "kotlin_next")
	_check(entry != null, "kotlin_next is missing from the Script method list")
	var n0 = holder.call("kotlin_next", 0)
	var n1 = holder.call("kotlin_next", 1)
	var n2 = holder.call("kotlin_next", 2)
	_check(int(n0) == 1, "kotlin_next(IDLE=0)=%s want=1" % str(n0))
	_check(int(n1) == 2, "kotlin_next(GUARD=1)=%s want=2" % str(n1))
	_check(int(n2) == 0, "kotlin_next(CHARGE=2)=%s want=0" % str(n2))
	_check(twin_next(2) == 0, "twin_next(2)=%s want=0" % str(twin_next(2)))
	if entry != null:
		_check(int(entry["args"].size()) == 1, "kotlin_next args=%s want=1" % str(entry["args"].size()))
		_check(int(entry["args"][0]["type"]) == TYPE_INT, "kotlin_next arg type=%s want=INT" % str(entry["args"][0]["type"]))
		_check(int(entry["return"]["type"]) == TYPE_INT, "kotlin_next return type=%s want=INT" % str(entry["return"]["type"]))
		_check((int(entry["flags"]) & METHOD_FLAG_VARARG) == 0, "kotlin_next carries the vararg flag: %s" % str(entry))
		print("ENUM_META_NEXT arg_type=", entry["args"][0]["type"], " arg_hint=", entry["args"][0]["hint"],
			" ret_type=", entry["return"]["type"], " ret_hint=", entry["return"]["hint"], " flags=", entry["flags"],
			" n0=", n0, " n1=", n1, " n2=", n2, " twin=", twin_next(2))

# --- 1.12 a plain Long method, the negative-control mutation target: INT arg, the doubled value (shared) -----------
func _plain() -> void:
	var entry = _method(store_res.get_script_method_list(), "kotlin_plain")
	_check(entry != null, "kotlin_plain is missing from the Script method list")
	var answer = holder.call("kotlin_plain", 3)
	_check(int(answer) == 6, "kotlin_plain(3)=%s want=6" % str(answer))
	if entry != null:
		_check(int(entry["args"].size()) == 1, "kotlin_plain args=%s want=1" % str(entry["args"].size()))
		_check(int(entry["args"][0]["type"]) == TYPE_INT, "kotlin_plain arg type=%s want=INT" % str(entry["args"][0]["type"]))
		print("ENUM_META_PLAIN args=", entry["args"].size(), " call=", answer)

# --- 1.12 the name-keyed Callable answers the published arity of both enum methods (shared) ------------------------
func _arity() -> void:
	var rank_arity := Callable(holder, "kotlin_rank").get_argument_count()
	var next_arity := Callable(holder, "kotlin_next").get_argument_count()
	_check(rank_arity == 1, "kotlin_rank name-keyed arity=%s want=1" % str(rank_arity))
	_check(next_arity == 1, "kotlin_next name-keyed arity=%s want=1" % str(next_arity))
	print("ENUM_META_ARITY rank=", rank_arity, " next=", next_arity)

# --- 1.12 every enum arg/return publishes hint=NONE and an empty hint_string in BOTH languages (shared) ------------
func _hints() -> void:
	var list = store_res.get_script_method_list()
	var all_none := true
	var all_empty := true
	for name in ["kotlin_rank", "kotlin_next", "kotlin_plain"]:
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
	_check(all_none, "an enum arg/return publishes a non-NONE hint")
	_check(all_empty, "an enum arg/return publishes a non-empty hint_string")
	print("ENUM_META_HINTS hint_none=", all_none, " hint_string_empty=", all_empty)

# --- 1.12 the per-argument/return usage bits are recorded as data (Kotlin CLASS_IS_ENUM 65542 vs C# Default 6) ------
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
	var rank_e = _method(list, "kotlin_rank")
	var next_e = _method(list, "kotlin_next")
	var plain_e = _method(list, "kotlin_plain")
	print("ENUM_META_USAGE rank_arg=", _arg_usage(rank_e, 0), " rank_ret=", _ret_usage(rank_e),
		" next_arg=", _arg_usage(next_e, 0), " next_ret=", _ret_usage(next_e),
		" plain_arg=", _arg_usage(plain_e, 0), " plain_ret=", _ret_usage(plain_e))

# --- 1.12 the class_name is recorded as data (Kotlin "EnumMetaStore.Posture" vs C# empty for a non-Object type) ----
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
	var rank_e = _method(list, "kotlin_rank")
	var next_e = _method(list, "kotlin_next")
	print("ENUM_META_CLASS rank_arg=", _arg_class(rank_e, 0), " rank_ret=", _ret_class(rank_e),
		" next_arg=", _arg_class(next_e, 0), " next_ret=", _ret_class(next_e))

# --- 1.12 the GDScript twin's own published type/hint anchors the native boundary shape (data, identical both runs) -
func _type_hint(entry: Variant, index: int) -> String:
	if entry == null or int(entry["args"].size()) <= index:
		return "-1/-1"
	return "%d/%d" % [int(entry["args"][index]["type"]), int(entry["args"][index]["hint"])]

func _twin_types() -> void:
	var list = get_script().get_script_method_list()
	print("ENUM_META_TWIN_TYPES rank_arg=", _type_hint(_method(list, "twin_rank"), 0),
		" next_arg=", _type_hint(_method(list, "twin_next"), 0))