extends Node

# A3/#42 acceptance: `Callable` as a boundary type — in both directions.
#
# Before this file the only callable a Kotlin closure could produce was one GDScript never got back: `connect`
# handed it straight to a signal and stopped. Here the same closure crosses as a *return value*, and an engine
# callable crosses as an *argument*, which is what a game needs for a deferred callback, a command queue, or a
# timer's `timeout` handler written in Kotlin.
#
# Each case therefore measures three independent things, in this order:
#  * what the **other side** saw — a GDScript counter for an incoming callable, a Kotlin field for a handout;
#  * what the **engine** said about the callable — `is_valid()`, `get_object_id()`, `get_signal_connection_list`,
#    `is_connected`, none of which consults our registry;
#  * what the **ledger** says when the process ends, which is the only evidence that a callable handed to
#    GDScript and then forgotten by it was still released rather than leaked.
#
# The lifetime rules are the product, not the test: a borrowed argument expires with the call that delivered it
# (`cb_stale`, no crash), a retained copy lives until released or until its instance dies, and a handout stays
# callable while its owner lives and reads invalid — never dangling — after the owner dies.
#
# Two refusals are asked for deliberately — D (an INT where a `Callable` is declared) and K (a call through a
# handout whose owner died) — and each makes the engine print an error, which the harness lists as expected for
# this scene. Case I is the engine's own `disconnect`, which 4.8-beta2 changed to return void
# (core/object/object.h:794), so it is asserted through the connection list instead.

const CALLABLE_PATH := "res://scripts/callable_store.kt"
const PLAYER_PATH := "res://scripts/player.kt"

var failures := 0
var store = null
var gd_fires := 0
var gd_total := 0
var inner_answer := ""

func gd_count(value: int) -> void:
	gd_fires += 1
	gd_total += value

var n_sink := 0
var n_signal_got := -1

signal n_relay(value: int)

func gd_sink(value: int) -> void:
	n_sink += value

func gd_reenter(value: int) -> void:
	# Re-enters the binding from *inside* a Kotlin call. This dispatch finishes here, with the caller's frame still
	# on the stack, which is the exact moment a borrow registry shared across frames would evict the wrong frame.
	inner_answer = store.call("kotlin_fire", gd_count, 1)

func _ready() -> void:
	print("CALLABLE_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	var callable_script = ResourceLoader.load(CALLABLE_PATH)
	var player_script = ResourceLoader.load(PLAYER_PATH)
	_check(callable_script != null and player_script != null, "A", "a driver script did not load")
	if callable_script == null or player_script == null:
		_finish()
		return

	# A: nothing is on the books before the test starts.
	var actor = Node2D.new()
	actor.set_script(player_script)
	add_child(actor)
	store = Node.new()
	store.set_script(callable_script)
	add_child(store)
	var base: String = _probe()
	print("CALLABLE_BASE=", base)
	_check(_value(base, "conn_created=") == 0.0, "A", "a Callable existed before the test: %s" % base)
	_check(_value(base, "cb_held=") == 0.0, "A", "a callable was retained before the test: %s" % base)

	# B: an incoming callable, fired inside the call that received it. The effect is measured on GDScript's side,
	# so a pass means the engine ran its own `Callable.call` for us, not that we called something of our own.
	var fired: String = store.call("kotlin_fire", gd_count, 7)
	print("CALLABLE_FIRE=", fired)
	_check(fired.contains("called=true"), "B", "a borrowed callable did not run: %s" % fired)
	_check(fired.contains("valid=true"), "B", "a live argument reported itself invalid: %s" % fired)
	_check(fired.contains("borrowed=true"), "B", "the argument wrapper was not a borrow: %s" % fired)
	_check(gd_fires == 1 and gd_total == 7, "B", "GDScript saw fires=%d total=%d" % [gd_fires, gd_total])
	var after_b: String = _probe()
	_check(_value(after_b, "cb_invoke=") == 1.0, "B", "the invoke was not counted: %s" % after_b)
	_check(_value(after_b, "conn_created=") == 0.0, "B", "an incoming callable built a custom Callable here: %s" % after_b)

	# C: the other shape GDScript hands over — a lambda, which is a `VariantCallable`, not an object and a method.
	var lambda = func(v): gd_fires += 1
	var flamb: String = store.call("kotlin_fire", lambda, 0)
	print("CALLABLE_LAMBDA=", flamb)
	_check(flamb.contains("called=true") and gd_fires == 2, "C", "a lambda argument did not run: %s" % flamb)
	_check(_value(_probe(), "cb_invoke=") == 2.0, "C", "the lambda invoke was not counted")

	# D: an INT where a `Callable` is declared. The boundary refuses by type; nothing runs and nothing is kept.
	# The call is wrapped in its own function on purpose: a GDScript runtime error aborts the frame it happened
	# in, so the same call written here straight in `_ready` would end the driver and no later case would run.
	var refused_argument = _fire_wrong_type(store, 123, 1)
	var after_d: String = _probe()
	print("CALLABLE_WRONGTYPE_STATE=", refused_argument, " ", after_d)
	_check(refused_argument == null, "D", "a refused call answered %s" % str(refused_argument))
	_check(_value(after_d, "err_invalid_argument=") == 1.0, "D", "a non-callable argument was accepted: %s" % after_d)
	_check(_value(after_d, "cb_borrowed=") == 2.0, "D", "a refused argument was still borrowed: %s" % after_d)
	_check(gd_fires == 2, "D", "the refused call reached GDScript")

	# E: a borrow kept in a field *without* retaining it. The call has ended, so the wrapper must expire.
	var stashed: String = store.call("kotlin_stash", gd_count)
	print("CALLABLE_STASH=", stashed)
	_check(stashed.contains("stashed borrowed=true"), "E", "the argument was not a borrow: %s" % stashed)
	var stale: String = store.call("kotlin_stale")
	print("CALLABLE_STALE=", stale)
	_check(stale.contains("called=false"), "E", "an expired borrow was still callable: %s" % stale)
	_check(stale.contains("valid=false"), "E", "an expired borrow still reported itself valid: %s" % stale)
	_check(gd_fires == 2 and gd_total == 7, "E", "the expired borrow fired something: fires=%d total=%d" % [gd_fires, gd_total])
	_check(_value(_probe(), "cb_stale=") == 1.0, "E", "the expired borrow was not counted as stale")

	# F: the same argument, retained on purpose. Now it survives a frame, which is the whole point of `retainFor`.
	var retained: String = store.call("kotlin_retain", gd_count)
	print("CALLABLE_RETAIN=", retained)
	_check(retained.contains("retained=true") and retained.contains("valid=true"), "F", "retain answered %s" % retained)
	await get_tree().process_frame
	var kept_fire: String = store.call("kotlin_fire_kept", 3)
	print("CALLABLE_KEPT_FIRE=", kept_fire)
	_check(kept_fire.contains("called=true"), "F", "a retained callable did not fire across a frame: %s" % kept_fire)
	_check(gd_fires == 3 and gd_total == 10, "F", "GDScript saw fires=%d total=%d" % [gd_fires, gd_total])
	var after_f: String = _probe()
	_check(_value(after_f, "cb_held=") == 1.0, "F", "the retained copy was not counted: %s" % after_f)
	_check(_value(after_f, "cb_invoke=") == 3.0, "F", "the retained fire was not counted: %s" % after_f)

	# G: release it, and the very same wrapper must stop working.
	var released: String = store.call("kotlin_release_kept")
	print("CALLABLE_RELEASE=", released)
	_check(released.contains("released=true"), "G", "release answered %s" % released)
	_check(released.contains("again=false"), "G", "a released callable was still fireable: %s" % released)
	_check(gd_fires == 3, "G", "the released callable still reached GDScript")
	var after_g: String = _probe()
	_check(_value(after_g, "cb_held_drops=") == 1.0, "G", "the release was not counted: %s" % after_g)
	# E's expired borrow and this released copy are the two `cb_stale` lines so far — the counter says a wrapper
	# that lost its backing Variant was refused, whichever of the two ways it lost it.
	_check(_value(after_g, "cb_stale=") == 2.0, "G", "the released wrapper was not refused as stale: %s" % after_g)

	# H: the outgoing direction. A Kotlin closure crosses back as a return value, and GDScript holds it like any
	# other Callable — including the engine's own answers about it.
	var made = store.call("kotlin_make")
	_check(typeof(made) == TYPE_CALLABLE, "H", "the returned value is a %s, not a Callable" % type_string(typeof(made)))
	_check(bool(made.is_valid()), "H", "a handout reported itself invalid to GDScript")
	_check(str(made) == "<CallableCustom>", "H", "the engine names it %s" % str(made))
	_check(int(made.get_object_id()) == int(store.get_instance_id()), "H",
		"the handout is bound to object %d, not its owner %d" % [int(made.get_object_id()), int(store.get_instance_id())])
	var counts0: String = store.call("kotlin_counts")
	print("CALLABLE_MADE=", str(made), " ", counts0, " state=", _probe())
	# Fired twice, once after a frame: the closure and its capture have to still be there next frame.
	made.call(4)
	await get_tree().process_frame
	made.call(6)
	var counts1: String = store.call("kotlin_counts")
	print("CALLABLE_HANDOUT_FIRED=", counts1)
	_check(counts1 == "fires=2 total=10", "H", "a handout fired %s" % counts1)
	var after_h: String = _probe()
	_check(_value(after_h, "conn_created=") == 1.0, "H", "the handout was not counted: %s" % after_h)
	_check(_value(after_h, "conn_handouts=") == 1.0, "H", "the handout breakdown is missing: %s" % after_h)
	_check(_value(after_h, "conn_calls=") == 2.0, "H", "the closure was not reached through the engine: %s" % after_h)

	# I: GDScript connects that returned callable to a *different* object's signal. This is the case a game uses
	# (a Kotlin handler on a scene node's `timeout`) and it only works if the engine accepts our custom callable.
	_check(actor.connect("kotlin_damaged", made) == OK, "I", "Godot refused to connect a Kotlin-made Callable")
	_check(_connections(actor) == 1.0, "I", "the engine does not list the handout: %d" % int(_connections(actor)))
	_check(actor.emit_signal("kotlin_damaged", 5) == OK, "I", "emit_signal refused the handout")
	_check(store.call("kotlin_counts") == "fires=3 total=15", "I", "the emit answered %s" % str(store.call("kotlin_counts")))
	# 4.8-beta2 made `Object::disconnect` return void (core/object/object.h:794), so the engine's own connection
	# list is the only available answer — which is the stronger check anyway.
	actor.disconnect("kotlin_damaged", made)
	_check(_connections(actor) == 0.0, "I", "the handout stayed in the emitter's list")

	# J: identity. Two GDScript variables from one `kotlin_reuse` are the same callable; a fresh `kotlin_make` is
	# not. Godot compares custom callables by `call_func` + `userdata`, so this is the engine's own rule at work.
	var first = store.call("kotlin_reuse")
	var second = store.call("kotlin_reuse")
	var other = store.call("kotlin_make")
	_check(first == second, "J", "one handout compared unequal across two calls")
	_check(first != other, "J", "two different closures compared equal")
	# The field is the Kotlin-side half of the identity claim: `kotlin_reuse` answers the *same* closure because it
	# still holds it, and `kotlin_make` answers a new one because it never looks at the field.
	_check(str(store.call("kotlin_state")).contains("made=true"), "J", "the reuse did not remember its handout")
	var after_j: String = _probe()
	_check(_value(after_j, "conn_created=") == 3.0, "J", "reuse or make built the wrong number of Callables: %s" % after_j)
	_check(_value(after_j, "conn_handouts=") == 3.0, "J", "the handout count is wrong: %s" % after_j)

	# K: the owner of a handout dies while GDScript still holds it. `is_valid()` must go false and a call must be
	# refused — the engine reports it, and nothing reaches the dead closure.
	var host = Node.new()
	host.set_script(callable_script)
	add_child(host)
	var theirs = host.call("kotlin_make")
	# `Callable(host, "kotlin_noop")` rather than `host.kotlin_noop`: indexed access on a scripted node goes
	# through `Object::get`, and this binding's property channel answers only `@Export`s, so a method name reads as
	# a missing key. The explicit constructor is the engine's own "bind this object to this method" and it reaches
	# `has_method`, which is the Kotlin table.
	var mine = store.call("kotlin_retain", Callable(host, "kotlin_noop"))
	print("CALLABLE_HOST_RETAIN=", mine)
	_check(mine.contains("retained=true"), "K", "a second host's method could not be retained: %s" % mine)
	var host_id = int(host.get_instance_id())
	host.free()
	_check(not bool(theirs.is_valid()), "K", "a handout outlived its owner as valid")
	# The engine asks `is_valid_func` *before* it reaches the function pointer: `Callable::callp` answers
	# CALL_ERROR_INSTANCE_IS_NULL for a custom callable whose `is_valid()` is false
	# (core/variant/callable.cpp:51-58), so a script that calls the dead handout anyway is refused by the engine and
	# our registry is never entered — `conn_miss` stays 0 and the handler is not reached. The call is wrapped in its
	# own function for the same reason D's is.
	var dead_call = _call_dead(theirs)
	_check(dead_call == null, "K", "a call through the dead handout answered %s" % str(dead_call))
	var after_miss: String = _probe()
	_check(_value(after_miss, "conn_miss=") == 0.0, "K", "the dead handout reached the Kotlin dispatch: %s" % after_miss)
	_check(_value(after_miss, "conn_calls=") == 3.0, "K", "the dead handout was counted as a closure call: %s" % after_miss)
	_check(str(store.call("kotlin_state")).contains("fires=3 total=15"), "K",
		"the dead closure still ran: %s" % str(store.call("kotlin_state")))
	_check(str(store.call("kotlin_fire_kept", 1)).contains("called=false"), "K",
		"a retained callable whose object died still fired")
	var after_k: String = _probe()
	print("CALLABLE_HOST_FREED_STATE=", after_k)
	# The copy belongs to the instance that asked for it — `store`, not `host` — so freeing the *target* object
	# leaves it registered and merely makes it invalid. `cb_held_drops` is still G's one release here; L is where
	# this copy goes back, with its owner.
	_check(_value(after_k, "cb_invoke_fail=") == 1.0, "K", "the dead-object call was not counted: %s" % after_k)
	_check(_value(after_k, "conn_handout_drops=") == 1.0, "K", "the freed owner's handout was not dropped: %s" % after_k)
	_check(_value(after_k, "cb_held_drops=") == 1.0, "K", "a copy owned by the live store was dropped with its target: %s" % after_k)
	_check(_value(after_k, "cb_held_live=") == 1.0, "K", "the retained copy disappeared with the object it points at: %s" % after_k)

	# M: a callable argument whose own call re-enters Kotlin. Firing `gd_reenter` runs a GDScript method that calls
	# `kotlin_fire` — a second, nested dispatch whose frame ends *inside* this one. The outer borrow points at the
	# caller's argument array, which is still alive, so it must survive the inner `endCall`: a borrow registry that
	# cleared everything on any frame end would answer `second=false` here. Measured with the clear-all version:
	# `CALLABLE_NESTED=first=true valid=false second=false`, `cb_stale=3`, failures=5 — this case is the guard.
	var nested_before: String = _probe()
	var fires_before := gd_fires
	var nested: String = store.call("kotlin_fire_nested", gd_reenter, 4)
	print("CALLABLE_NESTED=", nested, " inner=", inner_answer)
	_check(nested.contains("first=true"), "M", "the outer borrow did not fire: %s" % nested)
	_check(inner_answer.contains("called=true"), "M", "the nested dispatch did not fire its own borrow: %s" % inner_answer)
	_check(nested.contains("valid=true"), "M", "the outer borrow expired with the inner call: %s" % nested)
	_check(nested.contains("second=true"), "M", "the outer borrow was unusable after the inner call: %s" % nested)
	# Each `gd_reenter` run nests exactly one `kotlin_fire(gd_count, 1)`, so GDScript's own counter is the evidence
	# that two nested dispatches happened — not only that our wrappers said true.
	_check(gd_fires == fires_before + 2, "M", "the nested dispatches ran %d times, expected 2" % (gd_fires - fires_before))
	var after_m: String = _probe()
	# Two outer fires plus the two inner ones they each caused.
	_check(_value(after_m, "cb_invoke=") - _value(nested_before, "cb_invoke=") == 4.0, "M",
		"%d invokes across the nested case, expected 4: %s" % [
			int(_value(after_m, "cb_invoke=") - _value(nested_before, "cb_invoke=")), after_m])
	_check(_value(after_m, "cb_stale=") == 2.0, "M", "a live borrow was refused as stale: %s" % after_m)

	# N (P5-92, matrix 1.13): `@Export var trigger: Callable?` and `@Export var relay: GodotSignal?`. Published the way
	# GDScript publishes `@export var x: Callable` / `Signal` (BUILTIN export: the type, no hint, stored); set through
	# the engine's `set`, the callable outlives that call because the property retained a copy, a reassignment
	# releases the copy it replaced, a wrong type is refused with the field unchanged, and the empty value is null.
	var n_before: String = _probe()
	var props := {}
	for p in store.get_property_list():
		if p.name == "trigger" or p.name == "relay":
			props[p.name] = p
	_check(props.has("trigger") and props["trigger"].type == TYPE_CALLABLE and props["trigger"].hint == PROPERTY_HINT_NONE
		and (props["trigger"].usage & PROPERTY_USAGE_STORAGE) != 0 and (props["trigger"].usage & PROPERTY_USAGE_EDITOR) != 0,
		"N", "trigger is not published as a Callable export: %s" % str(props.get("trigger")))
	_check(props.has("relay") and props["relay"].type == TYPE_SIGNAL and props["relay"].hint == PROPERTY_HINT_NONE
		and (props["relay"].usage & PROPERTY_USAGE_STORAGE) != 0,
		"N", "relay is not published as a Signal export: %s" % str(props.get("relay")))
	var unset_c = store.get("trigger")
	var unset_s = store.get("relay")
	_check(typeof(unset_c) == TYPE_CALLABLE and unset_c.is_null(), "N", "an unset trigger is not Callable(): %s" % str(unset_c))
	_check(typeof(unset_s) == TYPE_SIGNAL and unset_s.is_null(), "N", "an unset relay is not Signal(): %s" % str(unset_s))
	var revert_c = callable_script.get_property_default_value("trigger")
	_check(typeof(revert_c) == TYPE_CALLABLE and revert_c.is_null(), "N", "the trigger default is not Callable(): %s" % str(revert_c))
	store.set("trigger", gd_count)
	var n_fires := gd_fires
	var n_fired: String = store.call("kotlin_fire_export", 5)
	_check(n_fired == "called=true retained=true valid=true" and gd_fires == n_fires + 1, "N",
		"the exported callable did not fire after its set ended: %s fires=%d" % [n_fired, gd_fires - n_fires])
	_check(store.get("trigger") == gd_count, "N", "trigger does not read back as the callable it was set to: %s" % str(store.get("trigger")))
	var n_one: String = _probe()
	_check(_value(n_one, "cb_held_live=") == _value(n_before, "cb_held_live=") + 1.0, "N", "the set did not keep one copy: %s" % n_one)
	store.set("trigger", gd_sink)
	var n_two: String = _probe()
	_check(_value(n_two, "cb_held_live=") == _value(n_one, "cb_held_live="), "N", "a reassignment did not release the copy it replaced: %s" % n_two)
	_check(_value(n_two, "cb_held_drops=") == _value(n_one, "cb_held_drops=") + 1.0, "N", "the replaced copy was not counted released: %s" % n_two)
	store.call("kotlin_fire_export", 7)
	_check(n_sink == 7, "N", "the reassigned callable did not fire: sink=%d" % n_sink)
	store.set("trigger", 5)
	_check(store.get("trigger") == gd_sink, "N", "an INT set replaced the callable: %s" % str(store.get("trigger")))
	store.set("trigger", Callable())
	var n_cleared: String = store.call("kotlin_export_state")
	_check(n_cleared.begins_with("trigger=false"), "N", "Callable() did not clear the export: %s" % n_cleared)
	_check(_value(_probe(), "cb_held_live=") == _value(n_before, "cb_held_live="), "N", "clearing did not release the copy: %s" % _probe())
	n_relay.connect(func(v): n_signal_got = v)
	store.set("relay", Signal(self, "n_relay"))
	var n_emitted: String = store.call("kotlin_emit_relay", 9)
	_check(n_emitted == "emitted n_relay" and n_signal_got == 9, "N", "the exported signal did not emit: %s got=%d" % [n_emitted, n_signal_got])
	_check(store.get("relay") == Signal(self, "n_relay"), "N", "relay does not read back as the signal it was set to: %s" % str(store.get("relay")))
	store.set("relay", Signal())
	_check(store.call("kotlin_export_state").ends_with("relay=null"), "N", "Signal() did not clear the export: %s" % store.call("kotlin_export_state"))
	print("CALLABLE_EXPORT=", n_fired, " ", n_emitted, " ", n_cleared)

	# O (P5-95, matrix 1.13): `List<Callable>` / `Map<String, Callable>` / `List<GodotSignal>` / `Map<String,
	# GodotSignal>` parameters and returns. Each Callable element is a borrow over a copy its frame owns: fired during
	# the call, expired after it (the copy destroyed at the frame end), kept past it only through `retainFor`. A
	# non-Callable element refuses the whole array (the one more typed-argument refusal counted in L).
	var o_before: String = _probe()
	var o_fires := gd_fires
	n_sink = 0
	var o_fired = store.call("kotlin_fire_all", [gd_count, gd_sink], 4)
	_check(o_fired == "fired=2 borrowed=true" and gd_fires == o_fires + 1 and n_sink == 4, "O",
		"the elements did not fire while borrowed: %s fires=%d sink=%d" % [str(o_fired), gd_fires - o_fires, n_sink])
	var o_after: String = _probe()
	_check(_value(o_after, "cb_elem_copies=") - _value(o_before, "cb_elem_copies=") == 2.0
		and _value(o_after, "cb_elem_drops=") - _value(o_before, "cb_elem_drops=") == 2.0
		and _value(o_after, "cb_elem_live=") == 0.0, "O", "the element copies did not end with their frame: %s" % o_after)
	_check(_value(o_after, "cb_held_live=") == _value(o_before, "cb_held_live=") + 1.0, "O", "retainFor did not keep one element: %s" % o_after)
	var o_kept = store.call("kotlin_fire_kept_element", 3)
	_check(o_kept == "kept=true stale=false" and n_sink == 7, "O", "the kept/expired elements answered %s sink=%d" % [str(o_kept), n_sink])
	var o_mapped = store.call("kotlin_fire_map", {"a": gd_sink, "b": gd_count}, 2)
	_check(o_mapped == "a=true,b=true" and n_sink == 9, "O", "the map elements answered %s sink=%d" % [str(o_mapped), n_sink])
	var o_refused = _fire_all_wrong(store)
	_check(o_refused == null and store.call("kotlin_fire_kept_element", 0) == "kept=true stale=false", "O",
		"a non-Callable element was not refused: %s" % str(o_refused))
	var o_list: Array = store.call("kotlin_callables")
	_check(o_list.size() == 1 and typeof(o_list[0]) == TYPE_CALLABLE and o_list[0] == gd_sink, "O", "the List<Callable> return was %s" % str(o_list))
	o_list[0].call(1)
	_check(n_sink == 10, "O", "the returned element did not call the GDScript method: sink=%d" % n_sink)
	var o_map: Dictionary = store.call("kotlin_callable_map")
	_check(o_map.size() == 1 and o_map["kept"] == gd_sink, "O", "the Map<String, Callable> return was %s" % str(o_map))
	o_list = []
	o_map = {}
	var s1 := Signal(self, "n_relay")
	var s2 := Signal(store, "tree_entered")
	var o_signals: Array = store.call("kotlin_signals", [s1, s2])
	_check(o_signals == [s2, s1], "O", "the List<GodotSignal> round trip was %s" % str(o_signals))
	var o_signal_map: Dictionary = store.call("kotlin_signal_map", {"x": s1})
	_check(o_signal_map.size() == 1 and o_signal_map["x"] == Signal(self, "n_relay_echo"), "O", "the Map<String, GodotSignal> return was %s" % str(o_signal_map))
	var relayed_meta := {}
	for sig in store.get_signal_list():
		if sig.name == "kotlin_relayed":
			relayed_meta = sig
	_check(relayed_meta.has("args") and relayed_meta.args.size() == 1 and relayed_meta.args[0].type == TYPE_SIGNAL, "O",
		"kotlin_relayed is not published with a Signal argument: %s" % str(relayed_meta))
	var o_got := []
	store.connect("kotlin_relayed", func(what): o_got.append(what))
	var o_relay = store.call("kotlin_relay", s1)
	_check(o_relay == "relayed n_relay" and o_got.size() == 1 and typeof(o_got[0]) == TYPE_SIGNAL and o_got[0] == s1, "O",
		"the Signal argument did not arrive as a Signal: %s %s" % [str(o_relay), str(o_got)])
	print("CALLABLE_ELEMENTS=", o_fired, " ", o_kept, " ", o_mapped, " ", o_relay)

	# P (P5-96, matrix 1.13): `List<Callable>` / `Map<String, Callable>` / `List<GodotSignal>` / `Map<String,
	# GodotSignal>` exports — GDScript's `Array[Callable]`-style exports (`25:` / `26:`). The property retains each
	# Callable element past the `set`, a reassignment releases the ones it replaced, a non-Callable element refuses the
	# whole value with the field unchanged, and every borrowed element copy the read made ends with the `set`.
	var p_before: String = _probe()
	var p_meta := {"hooks": [TYPE_ARRAY, "25:"], "handlers": [TYPE_DICTIONARY, "4:;25:"], "beacons": [TYPE_ARRAY, "26:"],
		"cues": [TYPE_DICTIONARY, "4:;26:"]}
	var p_props := {}
	for p in store.get_property_list():
		if p_meta.has(p.name):
			p_props[p.name] = p
	for name in p_meta:
		var info: Dictionary = p_props.get(name, {})
		_check(info.get("type") == p_meta[name][0] and info.get("hint") == PROPERTY_HINT_TYPE_STRING
			and info.get("hint_string") == p_meta[name][1], "P", "%s metadata %s" % [name, str(info)])
	n_sink = 0
	var p_fires := gd_fires
	store.set("hooks", [gd_count, gd_sink])
	var p_fired = store.call("kotlin_fire_hooks", 2)
	_check(p_fired == "fired=2 retained=true" and n_sink == 2 and gd_fires == p_fires + 1, "P",
		"the exported Callable list did not fire after its set: %s sink=%d" % [str(p_fired), n_sink])
	var p_one: String = _probe()
	_check(_value(p_one, "cb_held_live=") == _value(p_before, "cb_held_live=") + 2.0 and _value(p_one, "cb_elem_live=") == 0.0,
		"P", "the set did not retain two elements and end its copies: %s" % p_one)
	var hooks_back: Array = store.get("hooks")
	_check(hooks_back == [gd_count, gd_sink] and hooks_back.get_typed_builtin() == TYPE_CALLABLE, "P", "hooks read back as %s" % str(hooks_back))
	hooks_back = []
	store.set("hooks", [gd_sink])
	var p_two: String = _probe()
	_check(_value(p_two, "cb_held_live=") == _value(p_before, "cb_held_live=") + 1.0, "P", "a reassignment did not release the replaced elements: %s" % p_two)
	store.set("hooks", [gd_sink, 3])
	_check(store.call("kotlin_fire_hooks", 1) == "fired=1 retained=true" and _value(_probe(), "cb_elem_live=") == 0.0, "P",
		"a non-Callable element changed the list or left a copy: %s" % _probe())
	store.set("handlers", {"a": gd_sink})
	_check(store.call("kotlin_fire_handler", "a", 5) == "called=true" and n_sink == 8, "P", "the exported Callable map did not fire: sink=%d" % n_sink)
	store.set("beacons", [Signal(self, "n_relay"), Signal(store, "tree_entered")])
	store.set("cues", {"go": Signal(self, "n_relay")})
	n_signal_got = -1
	var p_cued = store.call("kotlin_cue", "go", 11)
	_check(p_cued == "cued n_relay beacons=n_relay+tree_entered" and n_signal_got == 11, "P", "the exported Signal containers answered %s got=%d" % [str(p_cued), n_signal_got])
	_check(store.get("beacons") == [Signal(self, "n_relay"), Signal(store, "tree_entered")] and store.get("cues") == {"go": Signal(self, "n_relay")},
		"P", "the Signal containers read back as %s / %s" % [str(store.get("beacons")), str(store.get("cues"))])
	store.set("hooks", [])
	store.set("handlers", {})
	_check(_value(_probe(), "cb_held_live=") == _value(p_before, "cb_held_live="), "P", "clearing did not release the retained elements: %s" % _probe())
	print("CALLABLE_EXPORT_CONTAINERS=", p_fired, " ", p_cued)

	# Q (P5-98, matrix 2.6): `vararg` of Callable / List<Long> / Vector2 / StringName / Int. Each element is read by the
	# single-parameter reader (a Callable element is a borrow of this call), the entry is published as vararg, zero
	# elements is an empty array, and one element of the wrong shape refuses the call (the third typed miss in L).
	n_sink = 0
	var q_fires := gd_fires
	var q_fired = store.call("kotlin_fire_each", 3, gd_count, gd_sink)
	_check(q_fired == "fired=2 borrowed=true" and n_sink == 3 and gd_fires == q_fires + 1, "Q",
		"the Callable vararg answered %s sink=%d" % [str(q_fired), n_sink])
	_check(store.call("kotlin_fire_each", 3) == "fired=0 borrowed=true", "Q", "an empty Callable vararg answered %s" % store.call("kotlin_fire_each", 3))
	_check(store.call("kotlin_list_sums", [1, 2], [], [10]) == "3,0,10", "Q", "the List<Long> vararg answered %s" % store.call("kotlin_list_sums", [1, 2], [], [10]))
	_check(store.call("kotlin_points", Vector2(1, 2), Vector2(3, 4)) == "1.0,2.0+3.0,4.0", "Q", "the Vector2 vararg answered %s" % store.call("kotlin_points", Vector2(1, 2), Vector2(3, 4)))
	_check(store.call("kotlin_names_of", &"a", &"b") == "a,b", "Q", "the StringName vararg answered %s" % store.call("kotlin_names_of", &"a", &"b"))
	_check(store.call("kotlin_ints", 1, 2, 3) == 6, "Q", "the Int vararg answered %s" % str(store.call("kotlin_ints", 1, 2, 3)))
	for entry in store.get_method_list():
		if entry["name"] == "kotlin_fire_each":
			_check((entry["flags"] & METHOD_FLAG_VARARG) != 0 and entry["args"].size() == 1, "Q", "kotlin_fire_each metadata %s" % str(entry))
	var q_refused = _fire_each_wrong(store)
	_check(q_refused == null and n_sink == 3, "Q", "a non-Callable vararg element was not refused: %s sink=%d" % [str(q_refused), n_sink])
	print("CALLABLE_VARARGS=", q_fired)

	# L: every local reference goes, then the nodes, then the ledger closes. GDScript holding a Callable keeps the
	# engine's own reference on it, so `conn_engine_freed` only balances once these variables are gone.
	store.call("kotlin_release_made")
	made = null
	first = null
	second = null
	other = null
	theirs = null
	actor.free()
	store.free()
	for i in range(6):
		if _value(_probe(), "pending_release=") == 0.0:
			break
		await get_tree().process_frame
	var exit: String = _probe()
	print("CALLABLE_TAIL_STATE=", exit)
	_check(_value(exit, "conn_created=") == 4.0, "L", "the test built %d Callables, expected 4: %s" % [int(_value(exit, "conn_created=")), exit])
	_check(_value(exit, "conn_handouts=") == 4.0, "L", "the handout breakdown does not cover them: %s" % exit)
	_check(_value(exit, "conn_open=") == 0.0, "L", "a signal connection was opened by this scene: %s" % exit)
	# Every handout ends one of three ways, and only the third is this scene's fault if it is missing: an explicit
	# `release()`, the owner's `siFree`, or nothing at all. GDScript's own `disconnect` is not one of them — it
	# drops the engine's copy, and our reference is a separate one.
	_check(_value(exit, "conn_disconnected=") + _value(exit, "conn_dropped_on_free=") + _value(exit, "conn_handout_drops=")
		== _value(exit, "conn_created="), "L", "the callable ledger does not balance: %s" % exit)
	_check(_value(exit, "conn_engine_freed=") == _value(exit, "conn_created="), "L",
		"a Callable the extension built never died: %s" % exit)
	_check(_value(exit, "conn_live=") == 0.0, "L", "a callable was left registered: %s" % exit)
	_check(_value(exit, "conn_handout_live=") == 0.0, "L", "a handout was left registered: %s" % exit)
	_check(_value(exit, "conn_bind_fail=") == 0.0, "L", "a callable method bind was missing: %s" % exit)
	_check(_value(exit, "conn_dead_owner=") == 0.0, "L", "a live closure was refused for a dead owner: %s" % exit)
	_check(_value(exit, "cb_held=") == _value(exit, "cb_held_drops="), "L", "the retained-callable ledger does not balance: %s" % exit)
	_check(_value(exit, "cb_held_live=") == 0.0, "L", "a retained Variant outlived the process: %s" % exit)
	_check(_value(exit, "cb_hold_fail=") == 0.0, "L", "a legitimate retain failed: %s" % exit)
	_check(_value(exit, "conn_slot_bad=") == 0.0, "L", "a Callable slot did not come back holding a CallableCustom: %s" % exit)
	_check(_value(exit, "instances_alive=") == 0.0, "L", "script instances outlived their owners: %s" % exit)
	_check(_value(exit, "script_refs_held=") == 0.0, "L", "a Script reference was left held: %s" % exit)
	_check(_value(exit, "pending_release=") == 0.0, "L", "the deferred release queue did not drain: %s" % exit)
	_check(_value(exit, "boundary=") == 0.0, "L", "a user fault escaped this scene: %s" % exit)
	# Not `dispatch_error`: the engine also asks a Kotlin instance for `_draw`, `_top_level_raise_self` and the
	# rest, and every one of those misses is a `dispatch_error` of its own. The one refusal this scene asked for
	# is the typed-argument counter, which no other case in this file touches.
	_check(_value(exit, "err_invalid_argument=") == 3.0, "L", "the asked-for refusals (D, O, Q) are not the only typed-argument misses: %s" % exit)
	_check(_value(exit, "cb_elem_live=") == 0.0 and _value(exit, "cb_elem_copies=") == _value(exit, "cb_elem_drops="), "L",
		"a Callable element copy outlived its frame: %s" % exit)
	print("CALLABLE_LEDGER host_id=", host_id)

	_finish()

func _finish() -> void:
	print("CALLABLE_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "callable_probe", failures)

func _fire_each_wrong(target) -> Variant:
	return target.call("kotlin_fire_each", 1, gd_sink, 5)

func _fire_all_wrong(target) -> Variant:
	return target.call("kotlin_fire_all", [gd_count, 5], 1)

func _fire_wrong_type(target, argument, value) -> Variant:
	return target.call("kotlin_fire", argument, value)

func _call_dead(callable) -> Variant:
	return callable.call(1)

func _connections(actor) -> float:
	# The engine's own view of the signal, so a pass is never only our registry agreeing with itself.
	return float(actor.get_signal_connection_list("kotlin_damaged").size())

func _probe() -> String:
	var probe = KotlinScript.new()
	return probe.probe_state()

func _value(state: String, key: String) -> float:
	var index := state.find(key)
	if index < 0:
		return -1.0
	var rest := state.substr(index + key.length())
	return float(rest.split(" ")[0])

func _check(condition: bool, case: String, detail: String) -> void:
	if not condition:
		failures += 1
		print("CALLABLE_FAIL ", case, ": ", detail)
