extends Node

# A3/#43 acceptance: a signal that carries more than one argument, emitted from Kotlin.
#
# Before this file the typed signal layer could emit exactly one engine INT. A combat log, a damage event or an
# inventory change needs the target, the amount and a source string in one emission, and the engine itself will
# not police it: `Object::emit_signalp` snapshots the connection list and forwards the emitter's own argument
# array untouched (core/object/object.cpp:1256-1340), so the arity and the types are only ever checked where the
# signal is *declared*. That is why `Node.emitSignal` takes a reference to the `@Signal` function rather than a
# name and a vararg — the declaration is the check.
#
# Each case therefore asks the same three questions, in this order:
#  * did the **listener** run, and did it receive each argument with the value and the Variant type emitted?
#  * what does the **engine** say about the emission itself — its return code, the object identities, the
#    reference count of an object argument before and after;
#  * what does the **ledger** say, which is the only place the silent cases are visible: a declared signal with
#    no connection, and an object argument that was already freed, both answer nothing at all to GDScript.
#
# Two refusals are asked for deliberately. `kotlin_emit_unheard` is the *accepted* silent case (`sig_emit_quiet`)
# because the engine answers ERR_UNAVAILABLE for an unlistened signal exactly as it does for a non-existent one,
# and only the declaration list tells them apart. `kotlin_emit_dead` is the refused case: turning a dead object
# argument into a quiet `null` would be the worst possible way to survive a lifetime bug, so it raises, is caught
# inside the script, and counts `sig_emit_refused`.

const SIGNAL_PATH := "res://scripts/signal_store.kt"

var failures := 0
var store = null

var bare_fires := 0
var pair_fires := 0
var mixed_fires := 0
var targeted_fires := 0
var refers_fires := 0

var last_pair := []
var last_mixed := []
var last_types := []
var last_target_id := -1
var last_refers_id := -1
var resource_count_inside := -1

func _on_bare() -> void:
	bare_fires += 1

func _on_pair(amount: int, extra: int) -> void:
	pair_fires += 1
	last_pair = [amount, extra]

func _on_mixed(amount: int, source: String, crit: bool, ratio: float) -> void:
	mixed_fires += 1
	last_mixed = [amount, source, crit, ratio]
	last_types = [typeof(amount), typeof(source), typeof(crit), typeof(ratio)]

func _on_targeted(target, amount: int) -> void:
	targeted_fires += 1
	last_target_id = int(target.get_instance_id())

func _on_refers(resource, amount: int) -> void:
	refers_fires += 1
	# Only the id and the count are recorded: storing the resource itself would take a reference that outlives
	# the emission and then read back as if the emission had kept one.
	last_refers_id = int(resource.get_instance_id())
	resource_count_inside = int(resource.get_reference_count())

func _ready() -> void:
	print("SIGNAL_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	var signal_script = ResourceLoader.load(SIGNAL_PATH)
	_check(signal_script != null, "A", "the driver script did not load")
	if signal_script == null:
		_finish()
		return

	store = Node.new()
	store.set_script(signal_script)
	add_child(store)
	var base: String = _probe()
	print("SIGNAL_BASE=", base)
	_check(_value(base, "sig_emits=") == 0.0, "A", "emissions happened before the test started: %s" % base)
	_check(_value(base, "sig_emit_quiet=") == 0.0, "A", "the quiet counter is not at zero: %s" % base)
	_check(_value(base, "sig_emit_refused=") == 0.0, "A", "the refusal counter is not at zero: %s" % base)
	_check(_value(base, "boundary=") == 0.0, "A", "a boundary fault happened before the test started: %s" % base)

	# B: zero arguments. A signal with nothing to carry still has to reach a listener that takes nothing.
	store.connect("kotlin_bare", Callable(self, "_on_bare"))
	store.call("kotlin_bare")
	_check(bare_fires == 1, "B", "a zero-argument signal reached the listener %d times" % bare_fires)
	var after_b: String = _probe()
	_check(_value(after_b, "sig_emits=") == 1.0, "B", "the zero-argument emit was not counted: %s" % after_b)

	# C: two arguments of one type — the shape the old one-argument channel could not express at all.
	store.connect("kotlin_pair", Callable(self, "_on_pair"))
	store.call("kotlin_pair", 20, 7)
	_check(pair_fires == 1, "C", "the two-argument signal reached the listener %d times" % pair_fires)
	print("SIGNAL_PAIR=", last_pair)
	_check(last_pair == [20, 7], "C", "the listener received %s, not [20, 7]" % str(last_pair))

	# D: four arguments, four different Variant types, in declaration order.
	store.connect("kotlin_mixed", Callable(self, "_on_mixed"))
	store.call("kotlin_mixed", 7, "aoe", true, 0.25)
	print("SIGNAL_MIXED=", last_mixed, " types=", last_types)
	_check(mixed_fires == 1, "D", "the four-argument signal reached the listener %d times" % mixed_fires)
	_check(last_mixed == [7, "aoe", true, 0.25], "D", "the listener received %s" % str(last_mixed))
	_check(last_types == [TYPE_INT, TYPE_STRING, TYPE_BOOL, TYPE_FLOAT], "D",
		"the engine delivered the types as %s" % str(last_types))
	var after_d: String = _probe()
	_check(_value(after_d, "sig_emits=") == 3.0, "D", "three emissions should be on the books by now: %s" % after_d)

	# E: an object argument. It crosses as an instance id, revalidated when the handler reads it.
	var target = Node2D.new()
	add_child(target)
	var target_id := int(target.get_instance_id())
	store.connect("kotlin_targeted", Callable(self, "_on_targeted"))
	store.call("kotlin_targeted", target, 4)
	print("SIGNAL_TARGETED id=", target_id, " seen=", last_target_id)
	_check(targeted_fires == 1, "E", "the object argument signal reached the listener %d times" % targeted_fires)
	_check(last_target_id == target_id, "E", "the handler saw object %d, emitted was %d" % [last_target_id, target_id])
	target.free()

	# F: a reference counted object argument. The engine's `Variant(Object)` runs `init_ref()` for these, so the
	# snapshot has to leave the count exactly where it found it — once the emission frame ends, not during it.
	var resource = LabelSettings.new()
	var count_before := int(resource.get_reference_count())
	store.connect("kotlin_refers", Callable(self, "_on_refers"))
	store.call("kotlin_refers", resource, 9)
	var count_after := int(resource.get_reference_count())
	var resource_id := int(resource.get_instance_id())
	print("SIGNAL_REFERS before=", count_before, " inside=", resource_count_inside, " after=", count_after)
	_check(refers_fires == 1, "F", "the RefCounted argument signal reached the listener %d times" % refers_fires)
	_check(last_refers_id == resource_id, "F",
		"the handler received object %d, emitted was %d" % [last_refers_id, resource_id])
	_check(count_after == count_before, "F",
		"the emission changed the reference count from %d to %d" % [count_before, count_after])
	_check(resource_count_inside >= count_before, "F",
		"the argument held no reference while the handler ran: inside=%d before=%d" % [resource_count_inside, count_before])

	# G: the silent success. A declared signal with no connection is not an error, but the engine answers
	# ERR_UNAVAILABLE for it — the same code it answers for a signal that was never declared.
	var before_g: String = _probe()
	store.call("kotlin_emit_unheard")
	var after_g: String = _probe()
	print("SIGNAL_QUIET=", after_g)
	_check(_value(after_g, "sig_emits=") == _value(before_g, "sig_emits="), "G",
		"an unlistened emission was counted as heard: %s" % after_g)
	_check(_value(after_g, "sig_emit_quiet=") == 1.0, "G", "the unlistened emission is not in the quiet ledger: %s" % after_g)
	_check(_value(after_g, "sig_emit_refused=") == 0.0, "G", "the unlistened emission was refused: %s" % after_g)
	_check(mixed_fires == 1, "G", "a signal nobody connected still reached a listener")

	# H: the refusal. An object argument that died before the emission must not become a quiet null.
	var before_h: String = _probe()
	var dead_answer: String = store.call("kotlin_emit_dead")
	var after_h: String = _probe()
	print("SIGNAL_DEAD=", dead_answer, " ", after_h)
	_check(dead_answer.contains("refused"), "H", "the dead object argument was emitted anyway: %s" % dead_answer)
	_check(_value(after_h, "sig_emit_refused=") == 1.0, "H", "the refusal was not counted: %s" % after_h)
	_check(targeted_fires == 1, "H", "a dead object argument still reached the listener")
	_check(_value(after_h, "boundary=") == 0.0, "H",
		"the script did not catch its own refusal, so the boundary guard saw it: %s" % after_h)

	# I: nothing moved that should not have. The emission channel owns no references and makes no callables.
	var tail: String = _probe()
	print("SIGNAL_TAIL=", tail)
	_check(_value(tail, "sig_emits=") == 5.0, "I", "heard emissions=%s, expected 5" % _value(tail, "sig_emits="))
	_check(_value(tail, "conn_open=") == 0.0, "I", "emission alone must not register a connection: %s" % tail)
	_check(_value(tail, "conn_created=") == 0.0, "I", "emission alone must not build a Callable: %s" % tail)
	_check(_value(tail, "owned_open=") == 0.0, "I", "an emitted object argument took an owned reference: %s" % tail)
	_check(_value(tail, "arg_reads=") >= 5.0, "I", "the driver calls did not read their arguments: %s" % tail)
	_check(_value(tail, "boundary=") == 0.0, "I", "a Kotlin exception escaped: %s" % tail)
	_check(int(store.call("kotlin_state").length()) > 0, "I", "the instance stopped answering")

	_finish()

func _finish() -> void:
	print("SIGNAL_RESULT failures=", failures)
	get_tree().quit(1 if failures > 0 else 0)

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
		print("SIGNAL_FAIL ", case, ": ", detail)
