extends Node

# A3/#43 second half acceptance: a connected Kotlin closure that reads an emission of any arity.
#
# The emitting side (scene/signal_probe.gd) could check itself because a `@Signal` declaration exists to reference.
# A connection has nothing to reference — it names a signal with a string, and the signals worth connecting to are
# the ones GDScript or the engine declared: `Timer.timeout()` has no arguments, `Area2D.body_entered(Node)` has one
# object. `Object::emit_signalp` forwards the emitter's array untouched (core/object/object.cpp:1256-1340), so the
# only place an argument can be checked on this side is the getter the handler asks for.
#
# Each case therefore asks three questions in order:
#  * did the **handler** run, and did each argument arrive with the kind and value the emitter passed?
#  * does the value still read back **after** the emission returned — the snapshot rule, which is what makes a
#    stored argument safe rather than a pointer into the emitter's frame;
#  * what does the **ledger** say, for the cases that answer nothing to GDScript: an unreadable ARRAY argument, a
#    getter asked for the wrong shape, an emission of the wrong arity at a legacy closure.
#
# The legacy `(Long) -> Unit` connection is measured here too, next to the typed ones, because its gate — one engine
# INT or a counted refusal — is what `closure_probe` case G1 has always asserted. A two-argument emission at such a
# connection reaches it with the first argument only; that is the old channel's documented shape, not a new rule.

const ARGS_PATH := "res://scripts/signal_args_store.kt"

signal gd_bare
signal gd_pair
signal gd_mixed
signal gd_one
signal gd_objects
signal gd_tricky
signal gd_legacy
signal gd_empty_legacy
signal gd_deferred

var failures := 0
var store = null
var handles := []

var noted := []
var pings := 0

func gd_note(one, two, three) -> void:
	noted = [one, two, three]

func gd_ping() -> void:
	pings += 1

func _ready() -> void:
	print("ARGS_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	var args_script = ResourceLoader.load(ARGS_PATH)
	_check(args_script != null, "A", "the driver script did not load")
	if args_script == null:
		_finish()
		return

	store = Node.new()
	store.set_script(args_script)
	add_child(store)
	var base: String = _probe()
	print("ARGS_BASE=", base)
	_check(_value(base, "sig_reads=") == 0.0, "A", "arguments were read before the test started: %s" % base)
	_check(_value(base, "sig_arg_refused=") == 0.0, "A", "a getter refused before the test started: %s" % base)
	_check(_value(base, "conn_open=") == 0.0, "A", "a connection was already open: %s" % base)
	_check(_value(base, "boundary=") == 0.0, "A", "a boundary fault happened before the test started: %s" % base)

	# B: zero arguments. The old channel could not deliver this at all — an emission with nothing to carry used to
	# be refused as a missing INT argument, so a timer or a mouse-enter signal never reached a Kotlin closure.
	var bare: String = store.call("kotlin_listen", self, "gd_bare")
	handles.append(_id(bare))
	_check(bare.contains("connected=true"), "B", "the closure did not connect: %s" % bare)
	var reads_b0 := _value(_probe(), "sig_reads=")
	emit_signal("gd_bare")
	var recall_b: String = store.call("kotlin_recall")
	print("ARGS_BARE=", recall_b)
	_check(recall_b.contains("hits=1"), "B", "a zero-argument emission did not reach the closure: %s" % recall_b)
	_check(recall_b.contains("size=0"), "B", "the closure saw %s arguments, expected none" % recall_b)
	_check(_value(_probe(), "sig_reads=") == reads_b0, "B", "an empty emission read something")

	# C: two arguments of different types, and the snapshot outliving the emission.
	var pair: String = store.call("kotlin_listen", self, "gd_pair")
	handles.append(_id(pair))
	var reads_c0 := _value(_probe(), "sig_reads=")
	emit_signal("gd_pair", 20, "seven")
	var recall_c: String = store.call("kotlin_recall")
	print("ARGS_PAIR=", recall_c)
	_check(recall_c.contains("size=2"), "C", "the closure saw %s" % recall_c)
	_check(recall_c.contains("kinds=INT|STRING"), "C", "the kinds arrived as %s" % recall_c)
	_check(recall_c.contains("values=20|seven"), "C", "the values arrived as %s" % recall_c)
	_check(_value(_probe(), "sig_reads=") == reads_c0 + 2.0, "C", "two arguments should be two reads: %s" % _probe())
	_check(store.call("kotlin_recall") == recall_c, "C", "the snapshot did not outlive the emitting frame")

	# D: four arguments, four Variant types, in emission order.
	var mixed: String = store.call("kotlin_listen", self, "gd_mixed")
	handles.append(_id(mixed))
	var reads_d0 := _value(_probe(), "sig_reads=")
	emit_signal("gd_mixed", 7, true, 0.25, "aoe")
	var recall_d: String = store.call("kotlin_recall")
	print("ARGS_MIXED=", recall_d)
	_check(recall_d.contains("kinds=INT|BOOL|FLOAT|STRING"), "D", "the kinds arrived as %s" % recall_d)
	_check(recall_d.contains("values=7|true|0.25|aoe"), "D", "the values arrived as %s" % recall_d)
	_check(_value(_probe(), "sig_reads=") == reads_d0 + 4.0, "D", "four arguments should be four reads: %s" % _probe())

	# D2: an INT read as a Double — the widening §0.4 第 7 条 already allows at a method parameter.
	var one: String = store.call("kotlin_listen_widened", self, "gd_one")
	handles.append(_id(one))
	emit_signal("gd_one", 3)
	_check(store.call("kotlin_detail").contains("widened=3.0"), "D2",
		"an INT emission did not widen: %s" % store.call("kotlin_detail"))

	# E: object arguments. They cross as instance ids, so the handler's wrappers have to name the same objects the
	# emitter passed, and the reference count has to be the engine's own answer at that moment.
	var target = Node2D.new()
	add_child(target)
	var resource = LabelSettings.new()
	var target_id := int(target.get_instance_id())
	var resource_id := int(resource.get_instance_id())
	var count_before := int(resource.get_reference_count())
	var objects: String = store.call("kotlin_listen_objects", self, "gd_objects")
	handles.append(_id(objects))
	var reads_e0 := _value(_probe(), "sig_reads=")
	emit_signal("gd_objects", target, resource)
	var detail_e: String = store.call("kotlin_detail")
	var count_after := int(resource.get_reference_count())
	print("ARGS_OBJECTS=", detail_e, " before=", count_before, " after=", count_after)
	_check(detail_e.contains("object_ids=%d,%d" % [target_id, resource_id]), "E",
		"the handler wrapped different objects: %s" % detail_e)
	_check(count_after == count_before, "E",
		"the emission changed the reference count from %d to %d" % [count_before, count_after])
	_check(_value(_probe(), "sig_reads=") == reads_e0 + 2.0, "E", "two object arguments should be two reads")

	# F: an argument with no Kotlin value. The ARRAY itself is not a fault — `kind()` names it — but asking `long()`
	# for it is, and the fault has to land in the ledger, not in the process.
	var tricky: String = store.call("kotlin_listen_refuse", self, "gd_tricky")
	handles.append(_id(tricky))
	var reads_f0 := _value(_probe(), "sig_reads=")
	emit_signal("gd_tricky", [1, 2, 3])
	var after_f: String = _probe()
	print("ARGS_TRICKY=", after_f)
	_check(store.call("kotlin_recall").contains("kinds=ARRAY"), "F",
		"an unreadable argument was not named: %s" % store.call("kotlin_recall"))
	_check(_value(after_f, "sig_arg_refused=") == 1.0, "F", "the wrong-shape read was not counted: %s" % after_f)
	_check(_value(after_f, "sig_reads=") == reads_f0, "F", "an ARRAY argument should not count as a read: %s" % after_f)
	_check(_value(after_f, "boundary=") == 1.0, "F", "the refusal did not reach the boundary: %s" % after_f)
	_check(_field(after_f, "boundary_sites=").contains("Callable.gd_tricky:1"), "F",
		"the refusal was not attributed to the signal: %s" % _field(after_f, "boundary_sites="))
	_check(int(store.call("kotlin_state").length()) > 0, "F", "the instance stopped answering after the refusal")

	# G: the legacy closure, both ways. An emission with no arguments must still be refused in front of the handler,
	# and a two-argument emission must still deliver its first one.
	var empty_legacy: String = store.call("kotlin_listen_legacy", self, "gd_empty_legacy")
	handles.append(_id(empty_legacy))
	emit_signal("gd_empty_legacy")
	var after_g1: String = _probe()
	_check(_value(after_g1, "conn_bad_arg=") == 1.0, "G",
		"a zero-argument emission at a legacy closure was not refused: %s" % after_g1)
	_check(store.call("kotlin_detail").contains("legacy_hits=0"), "G", "the legacy handler ran on a refused emission")
	var legacy: String = store.call("kotlin_listen_legacy", self, "gd_legacy")
	handles.append(_id(legacy))
	emit_signal("gd_legacy", 12, "ignored")
	_check(store.call("kotlin_detail").contains("legacy_hits=1"), "G", "the legacy handler did not run")
	_check(store.call("kotlin_detail").contains("legacy_total=12"), "G",
		"the legacy handler did not get the first argument: %s" % store.call("kotlin_detail"))

	# H: calling a GDScript callable with more than one argument, and with none.
	var note_callable: Callable = Callable(self, "gd_note")
	var fired: String = store.call("kotlin_fire", note_callable, 3)
	print("ARGS_FIRE=", fired, " noted=", noted)
	_check(fired.contains("ok=true"), "H", "the three-argument call failed: %s" % fired)
	_check(noted == [1, "two", true], "H", "GDScript received %s, expected [1, two, true]" % str(noted))
	var ping_callable: Callable = Callable(self, "gd_ping")
	var fired0: String = store.call("kotlin_fire", ping_callable, 0)
	_check(fired0.contains("ok=true"), "H", "the zero-argument call failed: %s" % fired0)
	_check(pings == 1, "H", "a zero-argument call did not reach GDScript: pings=%d" % pings)

	# I: a handout called with anything — nothing, then two arguments, then the same handout as a signal listener.
	var given: Callable = store.call("kotlin_give")
	given.call()
	_check(store.call("kotlin_detail").contains("given_size=0"), "I",
		"a handout called with no arguments read: %s" % store.call("kotlin_detail"))
	given.call(3, "x")
	_check(store.call("kotlin_detail").contains("given_values=3|x"), "I",
		"a handout called with two arguments read: %s" % store.call("kotlin_detail"))
	connect("gd_pair", given)
	var reads_i0 := _value(_probe(), "sig_reads=")
	emit_signal("gd_pair", 5, "hand")
	var detail_i: String = store.call("kotlin_detail")
	print("ARGS_HANDOUT=", detail_i)
	_check(detail_i.contains("given_hits=3"), "I", "the handout fired %s times, expected 3" % detail_i)
	_check(detail_i.contains("given_values=5|hand"), "I", "the handout read the emission as %s" % detail_i)
	_check(_value(_probe(), "sig_reads=") == reads_i0 + 4.0, "I",
		"one emission with two listeners should read four arguments: %s" % _probe())

	# J: a typed connection fired from Kotlin, which never touches the engine's argument array at all.
	var deferred: String = store.call("kotlin_listen", self, "gd_deferred")
	var deferred_id := _id(deferred)
	handles.append(deferred_id)
	var reads_j0 := _value(_probe(), "sig_reads=")
	var called_j: String = store.call("kotlin_defer", deferred_id)
	print("ARGS_DEFER=", called_j, " ", store.call("kotlin_recall"))
	_check(called_j.contains("called=true"), "J", "the deferred fire was refused: %s" % called_j)
	_check(store.call("kotlin_recall").contains("values=4|queued|false"), "J",
		"the deferred arguments arrived as %s" % store.call("kotlin_recall"))
	_check(_value(_probe(), "sig_reads=") == reads_j0, "J", "a Kotlin-side fire should read no engine arguments")

	# K: closing every connection and re-reading the ledger, which is the only way to tell a leak from a success.
	for handle in handles:
		var released: String = store.call("kotlin_release", handle)
		_check(released.contains("disconnected=true"), "K", "a connection could not be released: %s" % released)
	var tail: String = _probe()
	print("ARGS_TAIL=", tail)
	_check(_value(tail, "sig_emits=") == _value(base, "sig_emits="), "K",
		"the receiving side counted an emission of its own: %s" % tail)
	# The handout from case I is the one registration this scene leaves open on purpose: GDScript holds it, so
	# its `Callable` is alive and `conn_live` counts it. Every *connection* made above went through `kotlin_release`.
	_check(_value(tail, "conn_live=") == _value(tail, "conn_handout_live="), "K",
		"something other than the handout is still registered: %s" % tail)
	_check(_value(tail, "conn_handout_live=") == 1.0, "K", "the handout GDScript holds is not counted: %s" % tail)
	_check(_value(tail, "conn_open=") == _value(tail, "conn_disconnected="), "K",
		"open=%s disconnected=%s" % [_value(tail, "conn_open="), _value(tail, "conn_disconnected=")])
	_check(_value(tail, "cb_held_live=") == 0.0, "K", "a retained callable outlived the scene: %s" % tail)
	_check(_value(tail, "owned_open=") == 0.0, "K", "an argument wrapper took an owned reference: %s" % tail)
	_check(_value(tail, "boundary=") == 1.0, "K", "the only fault should be case F: %s" % tail)

	_finish()

func _finish() -> void:
	print("ARGS_RESULT failures=", failures)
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

func _field(state: String, key: String) -> String:
	var index := state.find(key)
	if index < 0:
		return ""
	var rest := state.substr(index + key.length())
	return rest.split(" ")[0]

func _id(answer: String) -> int:
	var index := answer.find("conn=")
	if index < 0:
		return -1
	var rest := answer.substr(index + 5)
	var space := rest.find(" ")
	return int(rest.substr(0, space) if space >= 0 else rest)

func _check(condition: bool, case: String, detail: String) -> void:
	if not condition:
		failures += 1
		print("ARGS_FAIL ", case, ": ", detail)
