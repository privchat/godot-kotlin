extends Node

# #32 acceptance: what a leaked extension object actually does on the way out.
#
# Every other session in this harness cleans up after itself, which is precisely why none of them has measured the
# situation a shipped game is really in — somebody forgets a `free()`. The engine never deletes a leaked object:
# `ObjectDB::cleanup` (core/object/object.cpp:2605-2642) only counts and warns, and `ResourceCache::clear`
# (core/io/resource.cpp:814-827) only clears its map. So `siFree` does not run for a leaked owner, and the A5 rule
# "siFree settles the ledger" meets the one case where the settlement never arrives.
#
# `GODOT_KOTLIN_LEAK` picks the residue, and the cases are separated by *who owns what is left behind*:
#
#  * plain / kotlin — objects nobody freed. In `plain` this binding never touched them (a bare `Node2D.new()`); in
#    `kotlin` it created the node through `Godot.instantiate2D` and did its job. Neither is residue the binding
#    owes an explanation for, and the session measures that they cost a warning and nothing else.
#  * instance / reference / closure — a script instance whose owner is still alive at exit, plus the two ledger
#    entries registered under it: a reference only its `siFree` could hand back, and a closure only its `siFree`
#    could disconnect. That is the extension's own residue, and it pins more than itself: the instance holds a
#    reference on its `Script`, so the resource is still in use when the engine finishes.
#
# The assertions check that the residue is *exactly what was left*, never less: a counter that quietly reset at
# shutdown would make a leak look safe, which is the failure this session exists to catch.

signal leaked(amount: int)

const LEAK_PATH := "res://scripts/leak_store.kt"

var failures := 0
var case_name := "none"
var window_objects := 0.0
var store = null
var store_script = null
var host = null
var witness := ""

func _ready() -> void:
	case_name = OS.get_environment("GODOT_KOTLIN_LEAK")
	if case_name == "":
		case_name = "none"
	print("LEAK_BEGIN godot=", Engine.get_version_info().get("string", "?"), " case=", case_name)

	store_script = ResourceLoader.load(LEAK_PATH)
	_check(store_script != null and store_script.get_class() == "KotlinScript", "L-a",
		"leak_store.kt loaded as %s" % ("null" if store_script == null else store_script.get_class()))
	if store_script == null:
		_finish()
		return

	# L-a: the owner is a Node2D inside the tree, so the instance sees its notifications like any real game node.
	host = Node2D.new()
	host.set_script(store_script)
	add_child(host)
	store = host
	var head: String = str(store.call("kotlin_state"))
	print("LEAK_HEAD_STATE=", head)
	_check(head.contains("script=LeakStore"), "L-a", "the dispatcher stopped: %s" % head)
	var mounted: String = await _settled()
	_check(_value(mounted, "instances_alive=") == 1.0, "L-a", "the node got no script instance: %s" % mounted)
	# The window starts here, with the script loaded and the instance mounted — the state all six cases share.
	# Object counts are measured across it rather than from process start, because the first processed frame adds
	# two engine objects of its own (measured: 1530 → 1532, then flat for every later frame), and those two are
	# there whether or not a single Kotlin object exists.
	window_objects = Performance.get_monitor(Performance.OBJECT_COUNT)

	match case_name:
		"none":
			await _clean_everything()
		"plain":
			await _leak_plain()
		"kotlin":
			await _leak_kotlin_object()
		"instance":
			_leak_instance()
		"reference":
			_leak_reference()
		"closure":
			await _leak_closure()
		_:
			_check(false, "L-z", "unknown GODOT_KOTLIN_LEAK=%s" % case_name)

	# L-z: the residue the case claimed is the residue the ledgers report, in the same process, before shutdown.
	var tail: String = await _settled()
	var objects := Performance.get_monitor(Performance.OBJECT_COUNT) - window_objects
	var want: Array = _expect()
	print("LEAK_TAIL_STATE=", tail)
	print("LEAK_TAIL_OBJECTS=", objects, " want_objects=", want[4])
	_check(_value(tail, "instances_alive=") == want[0], "L-z",
		"%d live instances at exit, expected %d: %s" % [int(_value(tail, "instances_alive=")), int(want[0]), tail])
	_check(_value(tail, "script_refs_held=") == want[3], "L-z",
		"%d script references held at exit, expected %d: %s" % [int(_value(tail, "script_refs_held=")), int(want[3]), tail])
	_check(_value(tail, "owned_live=") == want[1], "L-z",
		"%d owned references left, expected %d: %s" % [int(_value(tail, "owned_live=")), int(want[1]), tail])
	_check(_value(tail, "conn_live=") == want[2], "L-z",
		"%d live connections left, expected %d: %s" % [int(_value(tail, "conn_live=")), int(want[2]), tail])
	_check(objects == want[4], "L-z",
		"%d engine objects outlived the window, expected %d" % [int(objects), int(want[4])])
	_check(_value(tail, "boundary=") == 0.0, "L-z", "a guard fired on the way out: %s" % tail)
	_check(_value(tail, "ref_bind_fail=") == 0.0, "L-z", "a reference proc never bound: %s" % tail)
	_check(witness == want[5], "L-z", "the residue the instance can see is %s, expected %s" % [witness, want[5]])

	# The driver behaves like a well-written game to the last line: it gives up its own handles. Whether the
	# residue survives that is the whole question, and the exit counters printed by the extension answer it.
	store = null
	host = null
	store_script = null
	await get_tree().process_frame
	_finish()

# The control: every action the leak cases take, and every one of them undone.
func _clean_everything() -> void:
	print("LEAK_ORPHAN=", str(store.call("kotlin_make_orphan")))
	print("LEAK_DROP=", str(store.call("kotlin_drop_orphans")))
	print("LEAK_KEEP=", str(store.call("kotlin_keep_reference")))
	print("LEAK_RELEASE=", str(store.call("kotlin_release_all")))
	print("LEAK_CONNECT=", str(store.call("kotlin_keep_closure", self, "leaked")))
	emit_signal("leaked", 7)
	var state: String = str(store.call("kotlin_state"))
	print("LEAK_CLEAN_STATE=", state)
	_check(_field(state, "hits=") == "1" and _field(state, "total=") == "7", "L-b",
		"the closure did not run once with 7: %s" % state)
	print("LEAK_DISCONNECT=", str(store.call("kotlin_disconnect_all")))
	witness = str(store.call("kotlin_tail_witness"))
	print("LEAK_WITNESS=", witness)
	remove_child(host)
	host.free()

func _leak_plain() -> void:
	# A node the binding never saw: created by GDScript, left out of the tree, never freed.
	var stray = Node2D.new()
	_check(stray != null, "L-c", "the engine refused to hand out a plain Node2D")
	print("LEAK_PLAIN_ID=", stray.get_instance_id())
	await _clean_everything()
	# The engine still holds it, and GDScript — which never freed it and never added it to a parent — agrees.
	_check(is_instance_valid(stray), "L-c", "the plain leaked node was destroyed anyway")

func _leak_kotlin_object() -> void:
	print("LEAK_ORPHAN=", str(store.call("kotlin_make_orphan")))
	print("LEAK_KEEP=", str(store.call("kotlin_keep_reference")))
	print("LEAK_RELEASE=", str(store.call("kotlin_release_all")))
	print("LEAK_CONNECT=", str(store.call("kotlin_keep_closure", self, "leaked")))
	print("LEAK_DISCONNECT=", str(store.call("kotlin_disconnect_all")))
	witness = str(store.call("kotlin_tail_witness"))
	print("LEAK_WITNESS=", witness)
	remove_child(host)
	host.free()

func _leak_instance() -> void:
	witness = str(store.call("kotlin_tail_witness"))
	print("LEAK_WITNESS=", witness)
	# The owner leaves the tree and is never freed, so nothing ever calls siFree for its instance.
	remove_child(host)

func _leak_reference() -> void:
	print("LEAK_KEEP=", str(store.call("kotlin_keep_reference")))
	witness = str(store.call("kotlin_tail_witness"))
	print("LEAK_WITNESS=", witness)
	remove_child(host)

func _leak_closure() -> void:
	print("LEAK_CONNECT=", str(store.call("kotlin_keep_closure", self, "leaked")))
	emit_signal("leaked", 11)
	var state: String = str(store.call("kotlin_state"))
	print("LEAK_CLOSURE_STATE=", state)
	_check(_field(state, "hits=") == "1" and _field(state, "total=") == "11", "L-f",
		"the leaked closure did not run: %s" % state)
	witness = str(store.call("kotlin_tail_witness"))
	print("LEAK_WITNESS=", witness)
	remove_child(host)

# [instances_alive, owned_live, conn_live, script_refs_held, engine objects net over the window, witness line]
#
# The object column is a *net*: the window already contains the mounted host and the loaded `.kt`, so a case that
# frees the host reads one lower than a case that leaks it, and the `.kt` is held by this driver in every case
# until the last line. The absolute residue — 0/1/1/2/3/2 objects still alive at exit and how many resources the
# engine still lists — is what dev.py reads from the engine's own exit report, which cannot be confused by
# transients this process cannot see.
func _expect() -> Array:
	match case_name:
		"none":
			return [0.0, 0.0, 0.0, 0.0, -1.0, "sprites_alive=0 refs_alive=0 refs_count=0 conns_live=0"]
		"plain":
			return [0.0, 0.0, 0.0, 0.0, 0.0, "sprites_alive=0 refs_alive=0 refs_count=0 conns_live=0"]
		"kotlin":
			return [0.0, 0.0, 0.0, 0.0, 0.0, "sprites_alive=1 refs_alive=0 refs_count=0 conns_live=0"]
		"instance":
			return [1.0, 0.0, 0.0, 1.0, 0.0, "sprites_alive=0 refs_alive=0 refs_count=0 conns_live=0"]
		"reference":
			return [1.0, 1.0, 0.0, 1.0, 1.0, "sprites_alive=0 refs_alive=1 refs_count=1 conns_live=0"]
		"closure":
			return [1.0, 0.0, 1.0, 1.0, 0.0, "sprites_alive=0 refs_alive=0 refs_count=0 conns_live=1"]
	return [0.0, 0.0, 0.0, 0.0, 0.0, ""]

func _settled() -> String:
	var state: String = _probe()
	for index in range(8):
		if _value(state, "pending_release=") == 0.0:
			return state
		await get_tree().process_frame
		state = _probe()
	return state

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

func _finish() -> void:
	print("LEAK_RESULT case=", case_name, " failures=", failures)
	get_tree().quit(1 if failures > 0 else 0)

func _check(condition: bool, case: String, detail: String) -> void:
	if not condition:
		failures += 1
		print("LEAK_FAIL ", case, ": ", detail)
