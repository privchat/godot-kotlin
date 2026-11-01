extends Node

# A5/#36 acceptance: Kotlin closures as engine signal connections.
#
# The handler lives in closure_store.kt and captures the argument it was connected with, so every case below
# measures three different things at once: the Kotlin side (did *this* closure run, with *its* capture), the
# engine side (`get_signal_connection_list`, `is_connected` — not our registry's word for it), and the ledger
# (`conn_*`, which is what says nothing was leaked or left dangling when the process ends).
#
# The two teardown cases are the point of the file. `Object::_predelete` frees the script instance before
# `~Object` touches the connection lists (core/object/object.cpp:150, with :2402 for incoming slots and :2419 for
# outgoing ones), so freeing the node
# that *connected* must hand the engine its own `disconnect` back; and freeing the node that *emits* drops the
# connection inside the engine, silently, which our registry must survive without calling into a dead object.
#
# Faults are checked too: a handler that throws reaches a C function pointer, and a deferred call through an id
# that no longer exists has to be refused rather than guessed at. Each of those prints an engine error, which the
# harness lists as expected for this scene.

const CLOSURE_PATH := "res://scripts/closure_store.kt"
const PLAYER_PATH := "res://scripts/player.kt"

var failures := 0
var store = null

func _ready() -> void:
	print("CLOSURE_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	var closure_script = ResourceLoader.load(CLOSURE_PATH)
	var player_script = ResourceLoader.load(PLAYER_PATH)
	_check(closure_script != null and player_script != null, "A", "a driver script did not load")
	if closure_script == null or player_script == null:
		_finish()
		return

	# A: the emitter is a Kotlin Player, the closure owner is a Kotlin ClosureStore on a node of its own.
	var actor = Node2D.new()
	actor.set_script(player_script)
	add_child(actor)
	store = Node.new()
	store.set_script(closure_script)
	add_child(store)
	_check(actor.has_signal("kotlin_damaged"), "A", "the emitter has no script signal to connect to")
	_check(_value(_probe(), "conn_open=") == 0.0, "A", "connections existed before the test made any")

	# B: capture. `seed` belongs to the closure, `v` comes from the signal, so 5 + 100 is only reachable if the
	# handler kept the value it was built with.
	var first: String = store.call("kotlin_connect", actor, 100)
	print("CLOSURE_FIRST=", first)
	var id1 := _field(first, "conn=").to_int()
	_check(id1 > 0, "B", "connect answered %s" % first)
	_check(first.contains("connected=true"), "B", "Godot's own list does not hold the connection: %s" % first)
	_check(_connections(actor) == 1.0, "B", "the engine lists %d connections" % int(_connections(actor)))
	_check(actor.emit_signal("kotlin_damaged", 5) == OK, "B", "emit_signal refused the Kotlin signal")
	_check(store.call("kotlin_totals") == "hits=1 total=105 started=0", "B", "capture answered %s" % str(store.call("kotlin_totals")))
	var after_b: String = _probe()
	_check(_value(after_b, "conn_created=") == 1.0, "B", "the Callable was not counted: %s" % after_b)
	_check(_value(after_b, "conn_calls=") == 1.0, "B", "the closure was not reached through the engine: %s" % after_b)

	# C: two closures from one method, each with its own capture. They coexist only because the engine compares
	# custom callables by userdata, so a second connect() is a second connection rather than "already connected".
	var second: String = store.call("kotlin_connect", actor, 1000)
	var id2 := _field(second, "conn=").to_int()
	_check(id2 > 0 and id2 != id1, "C", "the second connection answered %s" % second)
	_check(_connections(actor) == 2.0, "C", "two captures did not become two connections: %s" % second)
	_check(actor.emit_signal("kotlin_damaged", 7) == OK, "C", "emit_signal refused while two closures were live")
	# 105 + (7+100) + (7+1000): both handlers run, in whatever order the engine's slot map walks.
	_check(store.call("kotlin_totals") == "hits=3 total=1219 started=0", "C", "two captures answered %s" % str(store.call("kotlin_totals")))

	# D: explicit disconnect, measured by the engine rather than by us.
	var off: String = store.call("kotlin_disconnect", id1)
	print("CLOSURE_DISCONNECT=", off)
	_check(off.contains("disconnected=true"), "D", "disconnect answered %s" % off)
	_check(off.contains("connected=false"), "D", "is_connected still says true after disconnect")
	_check(_connections(actor) == 1.0, "D", "the engine still lists the disconnected closure")
	_check(actor.emit_signal("kotlin_damaged", 3) == OK, "D", "emit_signal failed after disconnect")
	_check(store.call("kotlin_totals") == "hits=4 total=2222 started=0", "D", "the survivor answered %s" % str(store.call("kotlin_totals")))
	var after_d: String = _probe()
	_check(_value(after_d, "conn_disconnected=") == 1.0, "D", "the explicit release was not counted: %s" % after_d)
	_check(_value(after_d, "conn_engine_freed=") == 1.0, "D", "the disconnected Callable was never freed: %s" % after_d)

	# E: the deferred callback whose connection is already gone. The id was handed back, so this is a registry
	# miss — refused, and above all not called.
	var stale: String = store.call("kotlin_deferred", id1, 9)
	_check(stale.contains("called=false"), "E", "a dropped connection was still callable: %s" % stale)
	_check(stale.contains("hits=4") and stale.contains("total=2222"), "E", "the refused call changed state: %s" % stale)
	_check(_value(_probe(), "conn_miss=") == 1.0, "E", "the miss was not counted")

	# F: the host that connected dies before the node that emits. `siFree` has to give the engine its own
	# disconnect — after this the emitter must list one connection again, and emitting must stay silent.
	var host = Node.new()
	host.set_script(closure_script)
	add_child(host)
	var third: String = host.call("kotlin_connect", actor, 50)
	var id3 := _field(third, "conn=").to_int()
	_check(id3 > 0, "F", "a second host could not connect: %s" % third)
	_check(_connections(actor) == 2.0, "F", "the host's connection is not in the emitter's list")
	_check(actor.emit_signal("kotlin_damaged", 4) == OK, "F", "emit_signal failed with the host connected")
	_check(host.call("kotlin_totals") == "hits=1 total=54 started=0", "F", "the host's own capture answered %s" % str(host.call("kotlin_totals")))
	host.free()
	var after_f: String = _probe()
	print("CLOSURE_HOST_FREED_STATE=", after_f)
	_check(not is_instance_valid(host), "F", "the freed host still validates")
	_check(_value(after_f, "conn_dropped_on_free=") == 1.0, "F", "a freed host kept its connections: %s" % after_f)
	_check(_value(after_f, "conn_live=") == 1.0, "F", "the freed host's connection stayed registered: %s" % after_f)
	_check(_connections(actor) == 1.0, "F", "the emitter still lists a dead host's closure")
	_check(actor.emit_signal("kotlin_damaged", 6) == OK, "F", "emitting after the host died failed")
	# emit(4) reached both survivors, emit(6) only the store's own: 2222 + (4+1000) + (6+1000).
	_check(store.call("kotlin_totals") == "hits=6 total=4232 started=0", "F", "the survivor took the whole emit: %s" % str(store.call("kotlin_totals")))

	# G: the emitter-facing faults. Disconnect the survivor first so the engine lists exactly one closure, then
	# connect a handler that is wrong in two different ways.
	var cleared: String = store.call("kotlin_disconnect", id2)
	_check(cleared.contains("disconnected=true"), "G", "could not clear the survivor: %s" % cleared)
	_check(_connections(actor) == 0.0, "G", "the emitter still lists connections: %s" % str(_connections(actor)))
	var armed: String = store.call("kotlin_connect_boom", actor)
	var id4 := _field(armed, "conn=").to_int()
	_check(id4 > 0, "G", "the faulting closure could not connect: %s" % armed)
	# G1: emitted with no arguments at all — the guard in front of the handler, not the handler itself.
	actor.emit_signal("kotlin_damaged")
	_check(store.call("kotlin_totals") == "hits=6 total=4232 started=0", "G", "a bad-arity call reached the handler: %s" % str(store.call("kotlin_totals")))
	_check(_value(_probe(), "conn_bad_arg=") == 1.0, "G", "the rejected argument was not counted")
	# G2: the handler runs and throws on the way. The process has to survive it, the mutation before the throw
	# stays, and the one after it does not happen.
	actor.emit_signal("kotlin_damaged", 2)
	var after_g: String = _probe()
	print("CLOSURE_FAULT_STATE=", after_g)
	_check(store.call("kotlin_totals") == "hits=6 total=4232 started=1", "G", "the throwing handler answered %s" % str(store.call("kotlin_totals")))
	_check(_value(after_g, "boundary=") == 1.0, "G", "the closure fault was not counted: %s" % after_g)
	_check(_field(after_g, "boundary_sites=") == "Callable.kotlin_damaged:1", "G",
		"the fault was not attributed to the signal: %s" % _field(after_g, "boundary_sites="))
	_check(store.call("kotlin_disconnect", id4).contains("disconnected=true"), "G", "the faulting connection stayed live")

	# H: a signal that does not exist. The engine decides this one; the refusal has to leave nothing behind.
	var refused: String = store.call("kotlin_connect_named", actor, "no_such_signal", 1)
	print("CLOSURE_REFUSED=", refused)
	_check(_field(refused, "conn=").to_int() == -1, "H", "a nonexistent signal was accepted: %s" % refused)
	var after_h: String = _probe()
	_check(_value(after_h, "conn_refused_connect=") == 1.0, "H", "the refusal was not counted: %s" % after_h)
	_check(_value(after_h, "conn_open=") == 4.0, "H", "the refusal opened a connection: %s" % after_h)
	_check(_value(after_h, "conn_engine_freed=") == _value(after_h, "conn_created="), "H",
		"the refused Callable was never freed: %s" % after_h)

	# I: the emitter dies while a closure is still connected to it. The engine drops the connection itself; our
	# registry keeps the id, and giving it up later must not call into the freed object.
	var last: String = store.call("kotlin_connect", actor, 7)
	var id5 := _field(last, "conn=").to_int()
	_check(id5 > 0, "I", "the last closure could not connect: %s" % last)
	var actor_id = actor.get_instance_id()
	actor.free()
	_check(_value(_probe(), "instances_alive=") == 1.0, "I", "the freed emitter kept its script instance")
	_check(not bool(store.call("kotlin_alive", actor_id)), "I", "the live-object table still has the freed emitter")
	_check(not bool(store.call("kotlin_connected", id5)), "I", "a dead emitter still answers is_connected")
	store.free()
	var tail: String = _probe()
	print("CLOSURE_EMITTER_GONE_STATE=", tail)
	_check(_value(tail, "conn_dropped_on_free=") == 2.0, "I", "the closure outlived its host twice over: %s" % tail)
	_check(_value(tail, "conn_live=") == 0.0, "I", "a connection stayed registered after both ends died: %s" % tail)

	# Z: every ledger closes, and nothing else is left in the process. The frame wait is bounded rather than
	# guessed: the loader's construction references are given back by the language `_frame` hook, which the engine
	# reaches some time after `process_frame` is emitted, so the driver takes as many frames as it needs and then
	# asserts — a queue that never drains still fails here.
	for i in range(6):
		if _value(_probe(), "pending_release=") == 0.0:
			break
		await get_tree().process_frame
	var exit: String = _probe()
	print("CLOSURE_TAIL_STATE=", exit)
	_check(_value(exit, "conn_created=") == 6.0, "Z", "the test made %d Callables, expected 6" % int(_value(exit, "conn_created=")))
	_check(_value(exit, "conn_open=") == _value(exit, "conn_disconnected=") + _value(exit, "conn_dropped_on_free="), "Z",
		"the connection ledger does not balance: %s" % exit)
	_check(_value(exit, "conn_engine_freed=") == _value(exit, "conn_created="), "Z",
		"a Callable the extension built never died: %s" % exit)
	_check(_value(exit, "conn_live=") == 0.0, "Z", "a closure was left registered: %s" % exit)
	_check(_value(exit, "conn_bind_fail=") == 0.0, "Z", "a signal method bind was missing: %s" % exit)
	_check(_value(exit, "conn_dead_owner=") == 0.0, "Z", "a live call was refused for a dead owner: %s" % exit)
	_check(_value(exit, "instances_alive=") == 0.0, "Z", "script instances outlived their owners: %s" % exit)
	_check(_value(exit, "owned_live=") == 0.0, "Z", "a reference counted object was left owned: %s" % exit)
	_check(_value(exit, "script_refs_held=") == 0.0, "Z", "a Script reference was left held: %s" % exit)
	_check(_value(exit, "pending_release=") == 0.0, "Z", "the deferred release queue did not drain: %s" % exit)

	_finish()

func _finish() -> void:
	print("CLOSURE_RESULT failures=", failures)
	get_tree().quit(1 if failures > 0 else 0)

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

func _field(text: String, key: String) -> String:
	var index := text.find(key)
	if index < 0:
		return "-1"
	var rest := text.substr(index + key.length())
	var stop := rest.find(" ")
	return rest if stop < 0 else rest.substr(0, stop)

func _check(condition: bool, case: String, detail: String) -> void:
	if not condition:
		failures += 1
		print("CLOSURE_FAIL ", case, ": ", detail)
