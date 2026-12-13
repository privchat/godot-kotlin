extends Node

# P5-327 — matrix 6.3 (closure / Callable / signal ownership) parity, run in BOTH the Kotlin project and the official
# C# reference project by parity/csharp_reference.py, which swaps res://scripts/signal_ownership_store.kt ->
# res://scripts/SignalOwnershipStore.cs and compares every OWN line.
#
# What 1.13 (signal_meta_probe, P5-316) and 6.11 (bind_meta_probe, P5-321) already measured is NOT repeated here:
# signal metadata, a direct Callable.call, ONE_SHOT / DEFERRED / PERSIST flag readback, and a freed *bound* receiver.
# This driver measures the cells those two left open, all through the engine's own Object.connect / disconnect /
# is_connected / get_signal_connection_list:
#
#   * connection IDENTITY. Object::connect keys the slot map by *p_callable.get_base_comparator()
#     (core/object/object.cpp:1624-1625, "compare with the base callable, so binds can be ignored"), so the same
#     method callable twice is ERR_INVALID_PARAMETER (:1630) and two different binds of one method are still ONE
#     connection.
#   * CONNECT_REFERENCE_COUNTED. A repeat connect increments instead of refusing (:1626-1628, :1644-1646), and
#     _disconnect decrements and returns false while the count is still positive (:1717-1722).
#   * the two teardown orders. An incoming connection is registered on the TARGET object (:1641-1643), so freeing
#     the handler makes ~Object disconnect it from the emitter (:2419-2427); freeing the emitter drops its own
#     outgoing slots (:2402-2417) and leaves the handler and its callable alive. _predelete frees the script instance
#     first (:150), which is why neither order may call into a dead script.
#
# WHY EVERY COUNT HERE IS A DELTA. Measured, not assumed: a C# node carrying a [Signal] delegate is born with ONE
# connection already on that signal. CSharpLanguage::tie_managed_to_unmanaged calls connect_event_signals()
# (modules/mono/csharp_script.cpp:1429, also :1459), which walks the script chain and does
# `owner->connect(signal_name, Callable(memnew(EventSignalCallable(owner, signal_name))))` for every declared event
# signal (:1949-1964, no flags). That callable is the bridge behind the C# `event` (`obj.kotlin_ping += handler`):
# its call() forwards to CSharpInstance::raise_event_signal (signal_awaiter_utils.cpp:179-187, csharp_script.cpp:1796)
# and its get_as_text() is "<class>(<script>)::EventSignalMiddleman::<signal>" (:154-161). Teardown removes it again
# (:1966-1973, called from :1904/:1920/:2122). Kotlin's @Signal publishes metadata only, so its baseline is 0.
# OWN_EVENT_BASELINE prints that difference as DATA; every shared cell asserts `baseline + n`, never an absolute
# count, so the identity claim stays the engine's claim in both languages.
#
# Method-group identity is shared. Two independent captures must still connect separately.
# OWN_TWIN_DUP anchors duplicate refusal with a GDScript method on a GDScript emitter.

const STORE_PATH := "res://scripts/signal_ownership_store.kt"

# The twin anchor's emitter is this driver, so no store script and no event middleman are involved.
signal twin_ping(amount: int)

var failures := 0
var store_res = null
var tally := 0

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("OWN_FAIL ", detail)

func _host() -> Node:
	var host := Node.new()
	host.set_script(store_res)
	add_child(host)
	return host

func _connections(emitter) -> int:
	return emitter.get_signal_connection_list("kotlin_ping").size()

# Does the engine's list contain the C# event bridge? Same code in both projects; only the answer differs.
func _middleman(emitter) -> bool:
	for conn in emitter.get_signal_connection_list("kotlin_ping"):
		if str(conn["callable"]).contains("EventSignalMiddleman"):
			return true
	return false

func _drop(node: Node) -> void:
	remove_child(node)
	node.free()

# The GDScript witness: the engine's own language, copied verbatim into the C# project.
func _tally_ping(amount: int) -> void:
	tally += 1

func _ready() -> void:
	print("OWN_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	store_res = load(STORE_PATH)
	_check(store_res != null, "the ownership script resource did not load")
	if store_res == null:
		print("OWN_RESULT failures=", failures)
		preload("res://scene/probe_result.gd").finish(get_tree(), "signal_ownership_probe", failures)
		return
	_event_baseline()
	_method_identity()
	_bind_identity()
	_refcounted()
	_emitter_dies_first()
	_handler_dies_first()
	_language_callable()
	_twin_identity()
	print("OWN_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "signal_ownership_probe", failures)

# --- 6.3 what the language itself connects before the driver asks for anything: DATA, not a shared gate ----------
func _event_baseline() -> void:
	var emitter := _host()
	var count := _connections(emitter)
	print("OWN_EVENT_BASELINE connections=", count, " middleman=", _middleman(emitter))
	_drop(emitter)

# --- 6.3 the same method callable twice is one connection, refused by the engine (shared) -------------------------
func _method_identity() -> void:
	var emitter := _host()
	var handler := _host()
	var baseline := _connections(emitter)
	var cb := Callable(handler, "kotlin_on_ping")
	_check(emitter.connect("kotlin_ping", cb) == OK, "the first method connect was refused")
	var second := emitter.connect("kotlin_ping", cb)
	_check(second == ERR_INVALID_PARAMETER,
		"the same method callable connected twice answered %s want=ERR_INVALID_PARAMETER" % str(second))
	var explicit := _connections(emitter) - baseline
	_check(explicit == 1, "a duplicate connect made %s explicit connections want=1" % str(explicit))
	_check(emitter.emit_signal("kotlin_ping", 5) == OK, "emit refused with one method connection")
	_check(emitter.emit_signal("kotlin_ping", 7) == OK, "the second emit refused")
	var hits := int(handler.call("kotlin_hits"))
	_check(hits == 2, "two emits through one connection delivered %s hits want=2" % str(hits))
	print("OWN_METHOD_DUP second=", second, " explicit=", explicit, " hits=", hits)
	emitter.disconnect("kotlin_ping", cb)
	_drop(emitter)
	_drop(handler)

# --- 6.3 binds are ignored for identity: two tails of one method are still one connection (shared) ----------------
func _bind_identity() -> void:
	var emitter := _host()
	var handler := _host()
	var baseline := _connections(emitter)
	var base := Callable(handler, "kotlin_plain")
	var first := emitter.connect("kotlin_ping", base.bind(1))
	_check(first == OK, "a bound method callable could not connect: %s" % str(first))
	var second := emitter.connect("kotlin_ping", base.bind(2))
	_check(second == ERR_INVALID_PARAMETER,
		"a different bind of one method answered %s want=ERR_INVALID_PARAMETER" % str(second))
	var explicit := _connections(emitter) - baseline
	_check(explicit == 1, "two binds of one method made %s explicit connections want=1" % str(explicit))
	print("OWN_BIND_IDENTITY first=", first, " second=", second, " explicit=", explicit)
	emitter.disconnect("kotlin_ping", base.bind(1))
	_drop(emitter)
	_drop(handler)

# --- 6.3 CONNECT_REFERENCE_COUNTED: the repeat counts, and it takes two disconnects to drop it (shared) -----------
func _refcounted() -> void:
	var emitter := _host()
	var handler := _host()
	var baseline := _connections(emitter)
	var cb := Callable(handler, "kotlin_on_ping")
	var flag := Object.CONNECT_REFERENCE_COUNTED
	var first := emitter.connect("kotlin_ping", cb, flag)
	var second := emitter.connect("kotlin_ping", cb, flag)
	_check(first == OK and second == OK,
		"CONNECT_REFERENCE_COUNTED refused a repeat: %s/%s" % [str(first), str(second)])
	var explicit := _connections(emitter) - baseline
	_check(explicit == 1, "two reference-counted connects made %s explicit connections want=1" % str(explicit))
	emitter.disconnect("kotlin_ping", cb)
	var after_one := emitter.is_connected("kotlin_ping", cb)
	_check(after_one, "one disconnect dropped a twice-referenced connection")
	_check(_connections(emitter) - baseline == 1, "one disconnect removed the slot from the engine's list")
	emitter.disconnect("kotlin_ping", cb)
	var after_two := emitter.is_connected("kotlin_ping", cb)
	_check(not after_two, "two disconnects left a twice-referenced connection connected")
	var explicit_after := _connections(emitter) - baseline
	_check(explicit_after == 0, "two disconnects left %s explicit connections want=0" % str(explicit_after))
	print("OWN_REFCOUNT first=", first, " second=", second, " explicit=", explicit,
		" after_one=", after_one, " after_two=", after_two, " explicit_after=", explicit_after)
	_drop(emitter)
	_drop(handler)

# --- 6.3 the emitter dies first: the handler and its callable live on, the Signal value does not (shared) ---------
func _emitter_dies_first() -> void:
	var emitter := _host()
	var handler := _host()
	var baseline := _connections(emitter)
	var cb := Callable(handler, "kotlin_plain")
	_check(emitter.connect("kotlin_ping", cb) == OK, "connect for the emitter-first teardown refused")
	var sig := Signal(emitter, "kotlin_ping")
	var emitter_id := emitter.get_instance_id()
	_check(sig.get_object() != null, "the Signal value has no object while the emitter lives")
	_check(sig.get_connections().size() - baseline == 1,
		"the Signal value does not see the emitter's connection list")
	_drop(emitter)
	var handler_alive := is_instance_valid(handler)
	var callable_valid := cb.is_valid()
	# Signal has no is_valid(). The live channel is the ObjectDB lookup behind get_object()
	# (core/variant/callable.h:186, callable.cpp:490-492); is_null() only tests id+name emptiness
	# (callable.h:183-185) and stays false after a free. get_connections() returns an empty Array
	# without a diagnostic when the object is gone (callable.cpp:568-572), unlike is_connected().
	var signal_gone := sig.get_object() == null
	var signal_conns := sig.get_connections().size()
	var id_kept := sig.get_object_id() == emitter_id
	_check(handler_alive, "freeing the emitter freed the handler too")
	_check(callable_valid, "freeing the emitter invalidated a callable that points at the handler")
	_check(signal_gone, "a Signal value still resolves its emitter after the emitter was freed")
	_check(signal_conns == 0, "a freed emitter's Signal value still lists %s connections want=0" % str(signal_conns))
	_check(id_kept, "the Signal value forgot the object id it was built with")
	# The manual channel: a callable is not owned by the signal it was connected to, so it still answers.
	var manual = cb.call(3)
	_check(int(manual) == 6, "the manual call after the emitter died answered %s want=6" % str(manual))
	print("OWN_EMITTER_FREE handler_alive=", handler_alive, " callable_valid=", callable_valid,
		" signal_gone=", signal_gone, " signal_conns=", signal_conns, " id_kept=", id_kept, " manual=", manual)
	_drop(handler)

# --- 6.3 the handler dies first: the engine drops the incoming connection from the emitter's list (shared) --------
func _handler_dies_first() -> void:
	var emitter := _host()
	var handler := _host()
	var baseline := _connections(emitter)
	var cb := Callable(handler, "kotlin_on_ping")
	_check(emitter.connect("kotlin_ping", cb) == OK, "connect for the handler-first teardown refused")
	tally = 0
	var witness := Callable(self, "_tally_ping")
	_check(emitter.connect("kotlin_ping", witness) == OK, "the GDScript witness could not connect")
	var before := _connections(emitter) - baseline
	_check(before == 2, "the emitter lists %s explicit connections want=2" % str(before))
	_drop(handler)
	var after := _connections(emitter) - baseline
	_check(after == 1, "freeing the handler left %s explicit connections want=1" % str(after))
	var emit := emitter.emit_signal("kotlin_ping", 4)
	_check(emit == OK, "emit refused after the handler died")
	_check(tally == 1, "the surviving witness took %s hits want=1" % str(tally))
	print("OWN_HOST_FREE before=", before, " after=", after, " emit=", emit, " tally=", tally)
	emitter.disconnect("kotlin_ping", witness)
	_drop(emitter)

# --- 6.3 typed method identity vs independent closures
func _language_callable() -> void:
	var emitter := _host()
	var handler := _host()
	var baseline := _connections(emitter)
	var first = handler.call("kotlin_handler_callable")
	var second = handler.call("kotlin_handler_callable")
	_check(typeof(first) == TYPE_CALLABLE, "the language handout is not a Callable: %s" % str(typeof(first)))
	_check(typeof(second) == TYPE_CALLABLE, "the second handout is not a Callable: %s" % str(typeof(second)))
	var one := emitter.connect("kotlin_ping", first)
	_check(one == OK, "the language handout could not connect: %s" % str(one))
	var two := emitter.connect("kotlin_ping", second)
	var explicit := _connections(emitter) - baseline
	var other := _host()
	var different: Callable = other.call("kotlin_handler_callable")
	_check(first == second and first != different, "method identity did not include the receiver")
	_check(two == ERR_INVALID_PARAMETER and explicit == 1, "a typed handler connected twice")
	_check(first.get_argument_count() == 1 and first.is_valid(), "typed callback arity or validity changed")
	_check(emitter.connect("kotlin_ping", different) == OK, "different receiver refused")
	emitter.emit_signal("kotlin_ping", 3)
	_check(handler.call("kotlin_hits") == 1 and other.call("kotlin_hits") == 1, "typed handler delivery count")
	_check(emitter.is_connected("kotlin_ping", second), "second lookup did not find first connection")
	emitter.disconnect("kotlin_ping", second)
	emitter.emit_signal("kotlin_ping", 4)
	_check(handler.call("kotlin_hits") == 1 and other.call("kotlin_hits") == 2, "wrong receiver disconnected")
	emitter.disconnect("kotlin_ping", different)
	_drop(other)
	print("OWN_LANG_DUP second=", two, " explicit=", explicit,
		" args=", first.get_argument_count(), " valid=", first.is_valid())
	var click: Callable = handler.call("kotlin_click_callable")
	_check(click == handler.call("kotlin_click_callable") and click != first and click.get_argument_count() == 0, "zero argument method identity")
	click.call()
	_check(handler.call("kotlin_hits") == 11, "zero argument method not invoked")
	var a: Callable = handler.call("kotlin_fresh_callable")
	var b: Callable = handler.call("kotlin_fresh_callable")
	_check(a != b and a != first and b != first, "independent closures aliased")
	_check(emitter.connect("kotlin_ping", a) == OK and emitter.connect("kotlin_ping", b) == OK, "fresh closures refused")
	emitter.emit_signal("kotlin_ping", 1)
	_check(handler.call("kotlin_hits") == 13 and _connections(emitter) == baseline + 2, "fresh closures did not both run")
	emitter.disconnect("kotlin_ping", a)
	emitter.disconnect("kotlin_ping", b)
	_check(_connections(emitter) == baseline, "explicit connections leaked")
	print("OWN_LANG_CALLS hits=", handler.call("kotlin_hits"), " fresh=", a != b, " remaining=", _connections(emitter) - baseline)
	_drop(emitter)
	_drop(handler)

# --- the engine-level anchor: a GDScript method callable on this GDScript emitter, zero baseline in both ----------
func _twin_identity() -> void:
	var twin := Callable(self, "_tally_ping")
	var first := connect("twin_ping", twin)
	_check(first == OK, "the GDScript twin method could not connect")
	var second := connect("twin_ping", twin)
	_check(second == ERR_INVALID_PARAMETER,
		"the GDScript twin method connected twice answered %s want=ERR_INVALID_PARAMETER" % str(second))
	var count := get_signal_connection_list("twin_ping").size()
	_check(count == 1, "the GDScript twin made %s connections want=1" % str(count))
	print("OWN_TWIN_DUP second=", second, " connections=", count)
	disconnect("twin_ping", twin)