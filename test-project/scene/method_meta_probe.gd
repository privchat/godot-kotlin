extends Node2D

# P5-315 — matrix 2.5 (overloads) + 2.6 (default arguments / vararg) parity, run in BOTH the Kotlin project and the
# official C# reference project by parity/csharp_reference.py, which swaps res://scripts/method_meta_store.kt ->
# res://scripts/MethodMetaStore.cs and compares every METHOD_META line. The engine's real method-metadata path
# (Script.get_script_method_list / Callable.get_argument_count) and real dispatch (Object.call) are the channel for
# every cell; nothing here reads a language-private ledger. A GDScript twin is declared in this same file for the one
# shape GDScript can express — a trailing default — so the engine's own parser produces the metadata both scripts
# claim to match. GDScript cannot declare same-name overloads or a user vararg, so those cells have no twin.
#
# Cells that must hold in BOTH languages increment `failures`: one name published at three disjoint arity windows
# [0,1,2] and dispatched by argument count; the INT argument type; the name-keyed arity channel answering one published
# width; a default-free control entry (one INT arg, no defaults, no vararg flag) and its call; and a call that supplies
# every argument of a defaulted method. What differs (printed as data, never asserted as a shared pass/fail):
#   1. Default metadata — Kotlin publishes default_args [5]; C# publishes [] (ScriptMethodsGenerator.cs:285/356
#      defaultArguments:null). The GDScript twin publishes [5], like Kotlin.
#   2. Omitted argument — Kotlin substitutes b=5 and answers 8; C#'s trampoline requires the exact count
#      (ScriptMethodsGenerator.cs:469-476) and answers NIL. The GDScript twin substitutes, like Kotlin.
#   3. Vararg metadata — Kotlin publishes 0 declared args + METHOD_FLAG_VARARG; C# `params long[]` is one
#      PACKED_INT64_ARRAY arg and never sets the flag (MarshalUtils.cs:173-174, ScriptMethodsGenerator.cs:350-353).
#   4. Vararg call — positional rest collection answers 6 in Kotlin; C# expects a single packed-array argument, so
#      the same positional call is refused (NIL). The metadata cell shows C# publishes the parameter as an array.
#
# Every call that errors on EITHER side runs inside its own `func()`: GDScript's VM leaves the current function the
# moment a call errors (gdscript_vm.cpp:401), so an unisolated C# refusal would abandon the rest of _ready and the
# RESULT line would never print. The shared calls never error on either side and are made directly. On the Kotlin
# side every call here succeeds (Kotlin substitutes defaults and collects varargs), so the debug engine prints no
# error line; the two C# refusals are recorded by the harness as data, not asserted as a shared pass/fail.

func twin_default(a: int, b: int = 5) -> int:
	return a + b

var failures := 0
var holder = null
var store_res = null

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("METHOD_META_FAIL ", detail)

func _method(list: Array, name: String) -> Variant:
	for entry in list:
		if str(entry["name"]) == name:
			return entry
	return null

# An overload set puts several entries under one name, so a metadata read asks for the width it means.
func _method_at(list: Array, name: String, width: int) -> Variant:
	for entry in list:
		if str(entry["name"]) == name and int(entry["args"].size()) == width:
			return entry
	return null

func _ready() -> void:
	print("METHOD_META_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	store_res = load("res://scripts/method_meta_store.kt")
	holder = Node2D.new()
	holder.name = "Holder"
	holder.set_script(store_res)
	add_child(holder)
	_overloads()
	_plain_control()
	_default_full()
	_default_metadata()
	_omitted()
	_vararg_metadata()
	_vararg_calls()
	var before := failures
	_packed_calls()
	_check(packed_complete and failures == before, "shared packed calls did not complete")
	print("METHOD_META_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "method_meta_probe", failures)

# --- 2.5 one name, three counts: dispatch consults the count, the list publishes three disjoint windows ------------
func _overloads() -> void:
	var over0 = holder.call("kotlin_over")
	var over1 = holder.call("kotlin_over", 1)
	var over2 = holder.call("kotlin_over", 1, 2)
	_check(str(over0) == "over/0", "dispatch over()=%s want=over/0" % str(over0))
	_check(str(over1) == "over/1/1", "dispatch over(1)=%s want=over/1/1" % str(over1))
	_check(str(over2) == "over/2/1/2", "dispatch over(1,2)=%s want=over/2/1/2" % str(over2))
	print("METHOD_META_DISPATCH over0=", over0, " over1=", over1, " over2=", over2)
	var widths := []
	for entry in store_res.get_script_method_list():
		if str(entry["name"]) == "kotlin_over":
			widths.append(int(entry["args"].size()))
	widths.sort()
	_check(widths == [0, 1, 2], "overload widths=%s want=[0, 1, 2]" % str(widths))
	print("METHOD_META_OVERLOAD widths=", widths)
	# The one-argument window's parameter is an INT on both sides (Kotlin Long, C# long).
	var one = _method_at(store_res.get_script_method_list(), "kotlin_over", 1)
	_check(one != null and int(one["args"][0]["type"]) == TYPE_INT, "over(1) arg type=%s want=INT" % str(one))
	# The name-keyed channel has no count to ask with, so it answers for ONE entry. Which entry is first is a
	# language detail (printed as data); that the answer is a published width is shared.
	var arity := Callable(holder, "kotlin_over").get_argument_count()
	_check(arity in [0, 1, 2], "name-keyed arity=%s is not a published width" % str(arity))
	print("METHOD_META_ARITY name_keyed=", arity)

# --- 2.5/2.6 control: no default, no overload, no vararg — the entry shape every table already had -----------------
func _plain_control() -> void:
	var entry = _method_at(store_res.get_script_method_list(), "kotlin_plain", 1)
	_check(entry != null, "kotlin_plain is missing from the Script method list")
	var answer = holder.call("kotlin_plain", 3)
	_check(int(answer) == 6, "plain(3)=%s want=6" % str(answer))
	if entry != null:
		_check(int(entry["args"].size()) == 1, "plain args=%s want=1" % str(entry["args"].size()))
		_check(int(entry["default_args"].size()) == 0, "plain defaults=%s want=[]" % str(entry["default_args"]))
		_check(int(entry["args"][0]["type"]) == TYPE_INT, "plain arg type=%s want=INT" % str(entry["args"][0]["type"]))
		_check((int(entry["flags"]) & METHOD_FLAG_VARARG) == 0, "plain carries the vararg flag: %s" % str(entry))
		print("METHOD_META_PLAIN args=", entry["args"].size(), " defaults=", entry["default_args"].size(), " call=", answer)

# --- 2.6 a call that supplies every argument is shared; the GDScript twin agrees on the full call ------------------
func _default_full() -> void:
	var answer = holder.call("kotlin_default", 3, 4)
	_check(int(answer) == 7, "default(3,4)=%s want=7" % str(answer))
	_check(twin_default(3, 4) == 7, "twin_default(3,4)=%s want=7" % str(twin_default(3, 4)))
	print("METHOD_META_DEFAULT_FULL call=", answer, " twin=", twin_default(3, 4))

# --- 2.6 default metadata: the entry exists at width 2 on both sides; the published defaults are a difference -------
func _default_metadata() -> void:
	var entry = _method_at(store_res.get_script_method_list(), "kotlin_default", 2)
	_check(entry != null and int(entry["args"].size()) == 2, "kotlin_default not published at width 2: %s" % str(entry))
	var defaults := []
	if entry != null:
		for d in entry["default_args"]:
			defaults.append(d)
	# The GDScript twin's default comes from the engine's own parser: [5]. Kotlin matches it; C# publishes [].
	var twin_entry = _method_at(get_script().get_script_method_list(), "twin_default", 2)
	var twin_defaults := []
	if twin_entry != null:
		for d in twin_entry["default_args"]:
			twin_defaults.append(d)
	print("METHOD_META_DEFAULT defaults_size=", defaults.size(), " defaults=", defaults, " twin_defaults=", twin_defaults)

# --- 2.6 omitted argument: Kotlin substitutes (8), C# requires the exact count (NIL). Isolated: C# errors here ------
func _omitted() -> void:
	var f = func(): return holder.call("kotlin_default", 3)
	var answer = f.call()
	# The GDScript twin substitutes b=5 like Kotlin; this anchors what "omitted" means in the engine's own language.
	print("METHOD_META_OMITTED call=", answer, " twin=", twin_default(3))

# --- 2.6 vararg metadata: Kotlin 0 args + VARARG flag; C# one PACKED_INT64_ARRAY arg, no flag -----------------------
func _vararg_metadata() -> void:
	var entry = _method(store_res.get_script_method_list(), "kotlin_vararg")
	_check(entry != null, "kotlin_vararg is missing from the Script method list")
	var asize := -1
	var atype := -1
	var vararg := false
	if entry != null:
		asize = int(entry["args"].size())
		if asize > 0:
			atype = int(entry["args"][0]["type"])
		vararg = (int(entry["flags"]) & METHOD_FLAG_VARARG) != 0
	print("METHOD_META_VARARG args=", asize, " arg0_type=", atype, " vararg_flag=", vararg)

# --- 2.6 vararg call: Kotlin collects the positional rest list (6); C# wants one array arg and refuses (NIL) --------
func _vararg_calls() -> void:
	# Isolated: this call errors on the C# side (three positional args where the trampoline requires one array).
	var fp = func(): return holder.call("kotlin_vararg", 1, 2, 3)
	var positional = fp.call()
	print("METHOD_META_VARARG_CALL positional=", positional)

var packed_complete := false

func _packed_calls() -> void:
	var explicit = holder.call("kotlin_default", 3, 5)
	var empty = holder.call("kotlin_vararg", PackedInt64Array())
	var one = holder.callv("kotlin_vararg", [PackedInt64Array([-2])])
	var many = Callable(holder, "kotlin_vararg").call(PackedInt64Array([1, 2, 3]))
	var wide = holder.call("kotlin_vararg", PackedInt64Array([4294967297, -1]))
	var results := [explicit, empty, one, many, wide]
	_check(results == [8, 0, -2, 6, 4294967296] and results.all(func(v): return typeof(v) == TYPE_INT),
		"explicit default and packed rest values: %s" % [results])
	print("METHOD_META_PACKED values=", results)
	var store := Node2D.new()
	add_child(store)
	store.set_script(load("res://scripts/arity_store.kt"))
	var snapshot := PackedInt64Array([2, 4])
	var array_values := [
		store.call("arity_only_vararg", PackedInt64Array([4294967297, -1])),
		store.call("arity_debug_rest_int", PackedInt32Array([-1, 2147483647])),
		store.call("arity_debug_rest_float", PackedFloat32Array([0.5, -2.25])),
		store.call("arity_vararg_scale", PackedFloat64Array([1.5, 0.25])),
		store.call("arity_required_then_vararg", "tag", PackedStringArray(["猫", "", "end"])),
		store.call("arity_debug_rest_vector2", PackedVector2Array([Vector2.ONE])),
		store.call("arity_debug_rest_vector3", PackedVector3Array([Vector3.ZERO, Vector3.ONE])),
		store.call("arity_debug_rest_vector4", PackedVector4Array([Vector4.ONE])),
		store.call("arity_debug_rest_color", PackedColorArray([Color.RED, Color.GREEN])),
		store.call("arity_rest", 1, 2, PackedInt64Array()),
		store.call("arity_debug_rest_mutate", 10, snapshot),
	]
	_check(array_values == [4294967296, "-1/2147483647", "0.5/-2.25", 1.75, "tag:猫,,end", 1, 2, 1, 2, "rest/1/2/", "6/16"],
		"packed values %s" % [array_values])
	_check(snapshot == PackedInt64Array([2, 4]), "vararg mutation escaped the callee")
	print("METHOD_META_ARRAYS array_values=", array_values, " retained=", snapshot)

	# Compare the raw float32 components in storage order, independently of display precision.
	var inputs := [
		PackedVector2Array([Vector2(-1.25, 0.125), Vector2(0.1, -32.5)]),
		PackedVector3Array([Vector3(-2, 0.2, 1.75), Vector3(2.25, -3.5, 64)]),
		PackedVector4Array([Vector4(0.5, -4, 8, 0.3), Vector4(1.125, 3, -0.25, 16)]),
		PackedColorArray([Color(1.25, 0.4, 0.75, 0), Color(0.25, 0.5, 1, 0.625)]),
	]
	var methods := ["arity_bits_vector2", "arity_bits_vector3", "arity_bits_vector4", "arity_bits_color"]
	var observed := PackedStringArray()
	for i in inputs.size():
		var components := PackedStringArray()
		for bits in inputs[i].to_byte_array().to_int32_array():
			components.append(str(bits))
		var packed = store.call(methods[i], inputs[i])
		var via_callv = store.callv(methods[i], [inputs[i]])
		_check(packed == "/".join(components) and via_callv == packed, "component order " + methods[i])
		observed.append(str(packed))
		var empty_input = inputs[i].duplicate()
		empty_input.clear()
		_check(store.call(methods[i], empty_input) == "", "empty_input array " + methods[i])
	print("METHOD_META_COMPONENTS ", "|".join(observed))
	store.free()
	packed_complete = true
