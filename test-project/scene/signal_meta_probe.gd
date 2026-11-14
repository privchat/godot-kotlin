extends Node2D

# P5-316 — matrix 1.13 (StringName / Callable / Signal) + 6.3 (closure / Callable / signal ownership) parity, run in
# BOTH the Kotlin project and the official C# reference project by parity/csharp_reference.py, which swaps
# res://scripts/signal_meta_store.kt -> res://scripts/SignalMetaStore.cs and compares every SIGNAL_META line. The
# engine's real signal path (Object.get_signal_list / connect / emit_signal / disconnect) and the real Callable
# validity channel are the channel for every cell; nothing here reads a language-private ledger. A GDScript twin
# signal is declared in this same file so the engine's own parser produces the metadata both scripts claim to match.
#
# Cells that must hold in BOTH languages increment `failures`: the three signal names published with their argument
# counts (1 / 2 / 0) and Variant types (Long/long -> INT, String/string -> STRING); a connect/emit/disconnect round
# trip counted by a GDScript handler (two hits, then none after disconnect); a Callable built from a script method
# answering is_valid()==true and calling through; and the engine refusing a Callable whose host was freed
# (is_valid()==false). What may differ (printed as data, never asserted as a shared pass/fail): the published argument
# names, the signal flags and the per-argument usage. C# names a signal by stripping the required "EventHandler"
# suffix (ScriptSignalsGenerator.cs:138-139), takes argument names from the delegate parameters (:465), and publishes
# MethodFlags.Default (:473) with PropertyUsageFlags.Default per argument (:481); the Kotlin table publishes its own
# spelling. The twin anchors what the engine's native language publishes for the same one-INT-argument shape.
#
# Emission goes through Object.emit_signal, not by calling a Kotlin-only method: a C# [Signal] delegate publishes an
# event, not a callable method of the signal name, so the engine channel is the one both languages share.

signal twin_ping(amount: int)

var failures := 0
var holder = null
var store_res = null
var ping_hits := 0

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("SIGNAL_META_FAIL ", detail)

func _signal_entry(list: Array, name: String) -> Variant:
	for entry in list:
		if str(entry["name"]) == name:
			return entry
	return null

func _ready() -> void:
	print("SIGNAL_META_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	store_res = load("res://scripts/signal_meta_store.kt")
	holder = Node2D.new()
	holder.name = "Holder"
	holder.set_script(store_res)
	add_child(holder)
	_metadata()
	_connect_emit()
	_callable_validity()
	_freed_host()
	print("SIGNAL_META_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "signal_meta_probe", failures)

# --- 1.13 the three signals are published with their argument counts and Variant types (shared) --------------------
func _metadata() -> void:
	var list: Array = holder.get_signal_list()
	var ping = _signal_entry(list, "kotlin_ping")
	var pair = _signal_entry(list, "kotlin_pair")
	var bare = _signal_entry(list, "kotlin_bare")
	_check(ping != null, "kotlin_ping is missing from get_signal_list()")
	_check(pair != null, "kotlin_pair is missing from get_signal_list()")
	_check(bare != null, "kotlin_bare is missing from get_signal_list()")
	var ping_n := -1
	var pair_n := -1
	var bare_n := -1
	if ping != null:
		ping_n = int(ping["args"].size())
	if pair != null:
		pair_n = int(pair["args"].size())
	if bare != null:
		bare_n = int(bare["args"].size())
	_check(ping_n == 1, "kotlin_ping args=%s want=1" % str(ping_n))
	_check(pair_n == 2, "kotlin_pair args=%s want=2" % str(pair_n))
	_check(bare_n == 0, "kotlin_bare args=%s want=0" % str(bare_n))
	print("SIGNAL_META_SHAPES ping=", ping_n, " pair=", pair_n, " bare=", bare_n)
	var ping_t := -1
	var pair_t0 := -1
	var pair_t1 := -1
	if ping != null and ping_n == 1:
		ping_t = int(ping["args"][0]["type"])
	if pair != null and pair_n == 2:
		pair_t0 = int(pair["args"][0]["type"])
		pair_t1 = int(pair["args"][1]["type"])
	_check(ping_t == TYPE_INT, "kotlin_ping arg0 type=%s want=INT" % str(ping_t))
	_check(pair_t0 == TYPE_INT, "kotlin_pair arg0 type=%s want=INT" % str(pair_t0))
	_check(pair_t1 == TYPE_STRING, "kotlin_pair arg1 type=%s want=STRING" % str(pair_t1))
	print("SIGNAL_META_TYPES ping0=", ping_t, " pair0=", pair_t0, " pair1=", pair_t1)
	# The argument names, signal flags and per-argument usage are a language detail: printed as data, not asserted.
	if ping != null and ping_n == 1:
		print("SIGNAL_META_PING flags=", int(ping["flags"]), " arg0_name=", ping["args"][0]["name"], " arg0_usage=", int(ping["args"][0]["usage"]))
	if pair != null and pair_n == 2:
		print("SIGNAL_META_PAIR flags=", int(pair["flags"]), " arg0_name=", pair["args"][0]["name"], " arg1_name=", pair["args"][1]["name"])
	# The GDScript twin's metadata comes from the engine's own parser: the native spelling of the same shape.
	var twin = _signal_entry(get_script().get_script_signal_list(), "twin_ping")
	if twin != null and int(twin["args"].size()) == 1:
		print("SIGNAL_META_TWIN flags=", int(twin["flags"]), " arg0_name=", twin["args"][0]["name"], " arg0_usage=", int(twin["args"][0]["usage"]))

# --- 1.13/6.3 connect a GDScript handler, emit twice, disconnect, emit again: the count is shared ------------------
func _connect_emit() -> void:
	ping_hits = 0
	var handler := func(amount): ping_hits += 1
	_check(holder.connect("kotlin_ping", handler) == OK, "connect kotlin_ping refused")
	_check(holder.emit_signal("kotlin_ping", 5) == OK, "emit kotlin_ping(5) refused")
	_check(ping_hits == 1, "after first emit hits=%s want=1" % str(ping_hits))
	_check(holder.emit_signal("kotlin_ping", 9) == OK, "emit kotlin_ping(9) refused")
	_check(ping_hits == 2, "after second emit hits=%s want=2" % str(ping_hits))
	holder.disconnect("kotlin_ping", handler)
	holder.emit_signal("kotlin_ping", 1)
	_check(ping_hits == 2, "after disconnect hits=%s want=2" % str(ping_hits))
	print("SIGNAL_META_CONNECT hits=", ping_hits, " after_disconnect=", ping_hits)

# --- 6.3 a Callable from a script method is valid and calls through (shared) ---------------------------------------
func _callable_validity() -> void:
	var cb := Callable(holder, "kotlin_plain")
	_check(cb.is_valid(), "Callable(holder, kotlin_plain) is not valid")
	var answer = cb.call(3)
	_check(int(answer) == 6, "callable(3)=%s want=6" % str(answer))
	print("SIGNAL_META_CALLABLE valid=", cb.is_valid(), " call=", answer)

# --- 6.3 the engine refuses a Callable whose host was freed: is_valid() goes false (shared) ------------------------
func _freed_host() -> void:
	var victim = Node2D.new()
	victim.name = "Victim"
	victim.set_script(store_res)
	add_child(victim)
	var vcb := Callable(victim, "kotlin_plain")
	var before := vcb.is_valid()
	_check(before, "Callable(victim) is not valid before free")
	remove_child(victim)
	victim.free()
	var after := vcb.is_valid()
	_check(not after, "Callable(victim) still valid after host free")
	print("SIGNAL_META_FREED before=", before, " after=", after)