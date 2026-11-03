extends Node

# M2-C exception-boundary acceptance (#34).
#
# Three entries let Godot reach *user* Kotlin code, and every one of them is a C boundary: an exception that
# unwinds out of a `staticCFunction` does not fail one call, it terminates the process. This driver arms one
# fault per run through GODOT_KOTLIN_FAULT (1 = the constructor of res://scripts/fault_probe.kt throws,
# 2 = its `kotlin_state` throws, 3 = a plain method throws) and checks that the run survives, the answer is
# the guarded one, and the fault is attributed to the boundary that caught it. Mode 4 is the odd one out: it
# arms a memory fault instead of an exception, and the run is expected to end there (see F-g).
#
# Mode 2 deliberately hits two entries with one user method: `script.instance_state(id)` recomputes through
# `snapshot()`, while `node.call("kotlin_state")` is the dispatched table entry. They are separate sites in the
# histogram, so a single fault cannot be explained by the other guard.
#
# The counters are asserted absolutely, not as deltas, because nothing else in this process calls the faulting
# class — `probe_state()` itself never reads `snapshot()`, which is what keeps `boundary=` at exactly the
# number of faults driven here.

const FAULT_PATH := "res://scripts/fault_probe.kt"
const PLAYER_PATH := "res://scripts/player.kt"

var failures := 0
var nodes := []
var scripts := []
var probe = null

func _ready() -> void:
	var mode := OS.get_environment("GODOT_KOTLIN_FAULT")
	print("FAULT_BEGIN mode=", mode, " godot=", Engine.get_version_info().get("string", "?"))
	probe = KotlinScript.new()
	scripts.append(probe)

	# Each case loads and releases its own Script locals, so by the time `_cleanup` reads the balance the only
	# KotlinScript that can still be alive is `probe` — which is what makes `created == freed + 1` a check
	# rather than a guess about who is holding what.
	match mode:
		"1":
			_ctor_fault()
		"2":
			_state_fault()
		"3":
			_method_fault()
		"4":
			_memory_fault()
		_:
			_baseline()

	await _cleanup()

# F-a: a constructor that throws answers "no instance", the way every other instance_create failure does.
func _ctor_fault() -> void:
	var script = _load(FAULT_PATH)
	if script == null:
		return
	var node = Node2D.new()
	nodes.append(node)
	node.set_script(script)
	add_child(node)
	var state: String = probe.probe_state()
	print("FAULT_STATE=", state)
	_check(is_instance_valid(node), "F-a1", "the node did not survive its script's throwing constructor")
	_check(not node.has_method("kotlin_state"), "F-a1", "a node with no instance still advertises the table")
	_check(script.instance_state(node.get_instance_id()) == "missing", "F-a1",
		"the state registry holds an instance that was never created")
	_check(_value(state, "instance_create=") == 0.0, "F-a2", "an instance was created despite the fault")
	_check(_value(state, "instance_create_fail=") == 1.0, "F-a2", "the refusal was not counted: %s" % state)
	_check(_value(state, "last_create_error=") == -4.0, "F-a2", "the refusal did not report the constructor: %s" % state)
	_check(_value(state, "boundary=") == 1.0, "F-a3", "the constructor guard caught something else: %s" % state)
	_check(state.contains("boundary_sites=FaultProbe.<init>:1"), "F-a3",
		"the catch was not attributed to the constructor: %s" % state)
	# A failed instance never took its script reference, so the balance stays where it started.
	_check(_value(state, "script_refs_held=") == 0.0, "F-a4", "a failed instance creation held a Script reference")
	_check(_value(state, "instances_alive=") == 0.0, "F-a4", "the registry kept an instance that does not exist")
	# F-b: the language still dispatches for an ordinary script in the same process.
	var player = Node2D.new()
	nodes.append(player)
	var player_script = _load(PLAYER_PATH)
	if player_script == null:
		return
	player.set_script(player_script)
	add_child(player)
	_check(player.call("kotlin_ping") == "pong", "F-b", "dispatch stopped working after a constructor fault")
	_check(str(player.call("kotlin_state")).contains("tag=player-ready"), "F-b",
		"the engine did not run the lifecycle override after a constructor fault")

# The guarded answer at a method boundary is `invalidMethod`, which the engine turns into
# "Invalid call. Nonexistent function …" — and that error aborts the GDScript frame that raised it. Without this
# helper the assertions after a faulting call never run, and `failures=0` only proves the run did not crash.
# A contained frame still returns null to its caller, so the faulting answer is checkable.
func _call(node, method: String) -> Variant:
	return node.call(method)

# F-c: the state channel and the dispatched channel each take their own guarded answer.
func _state_fault() -> void:
	var script = _load(FAULT_PATH)
	if script == null:
		return
	var node = Node2D.new()
	nodes.append(node)
	node.set_script(script)
	add_child(node)
	_check(node.has_method("kotlin_state"), "F-c1", "a healthy instance stopped advertising the table")
	var text = script.instance_state(node.get_instance_id())
	var dispatched = _call(node, "kotlin_state")
	var state: String = probe.probe_state()
	print("FAULT_STATE=", state, " instance_state=", str(text))
	_check(text == "state-error", "F-c1", "instance_state did not take the guarded answer: %s" % str(text))
	_check(dispatched == null, "F-c2", "the faulting table entry returned %s instead of nothing" % str(dispatched))
	_check(_value(state, "instances_alive=") == 1.0, "F-c1", "the healthy instance was not registered")
	_check(_value(state, "boundary=") == 2.0, "F-c3", "the two state entries did not each catch once: %s" % state)
	_check(state.contains("FaultProbe.kotlin_state:1"), "F-c3", "the dispatch guard is missing: %s" % state)
	_check(state.contains("FaultProbe.snapshot:1"), "F-c3", "the registry guard is missing: %s" % state)
	# F-d: a method that does not fault still works on the same instance.
	_check(node.call("kotlin_ping") == "pong-fault", "F-d", "the instance stopped answering after a state fault")

# F-e: the already-proven method boundary, counted through the same funnel.
func _method_fault() -> void:
	var script = _load(FAULT_PATH)
	if script == null:
		return
	var node = Node2D.new()
	nodes.append(node)
	node.set_script(script)
	add_child(node)
	var answer = _call(node, "kotlin_ping")
	var state: String = probe.probe_state()
	print("FAULT_STATE=", state)
	_check(answer == null, "F-e1", "the faulting method returned %s" % str(answer))
	_check(_value(state, "boundary=") == 1.0, "F-e1", "the method guard caught something else: %s" % state)
	_check(state.contains("boundary_sites=FaultProbe.kotlin_ping:1"), "F-e1",
		"the catch was not attributed to the method: %s" % state)
	_check(_value(state, "instances_alive=") == 1.0, "F-e2", "a faulting method lost its instance")
	_check(_call(node, "kotlin_fault_mode") == "method", "F-e3", "the runtime did not recover after a method fault")
	_check(_call(node, "kotlin_ping") == null, "F-e3", "a second fault on the same method was not guarded again")
	_check(_value(probe.probe_state(), "boundary=") == 2.0, "F-e3",
		"the repeat fault did not reach the funnel")

# F-g: mode 4 does not throw — it faults. Nothing here is checked, because the process is not expected to
# reach the end of the call: the point is that a released product dies inside a Kotlin frame whose address the
# deployed `.dSYM` can name. `FAULT_CRASH_ARMED` is printed first so the report can be attributed to this call
# rather than to something earlier in the run.
func _memory_fault() -> void:
	var script = _load(FAULT_PATH)
	if script == null:
		return
	var node = Node2D.new()
	nodes.append(node)
	node.set_script(script)
	add_child(node)
	# stderr, not print(): this process is about to die from SIGSEGV, and a piped stdout is fully buffered, so a
	# line written there would still be in the buffer when the signal lands. The release product proved this —
	# debug's crash handler flushed on the way out, release's process just stopped.
	printerr("FAULT_CRASH_ARMED node=", node.get_instance_id())
	node.call("kotlin_ping")
	printerr("FAULT_CRASH_SURVIVED")

# F-f: with no switch set the class is ordinary, which is what every other driver — phase1l above all —
# depends on: a fault-injection script that faulted by default would hide the boundary it tests.
func _baseline() -> void:
	var script = _load(FAULT_PATH)
	if script == null:
		return
	var node = Node2D.new()
	nodes.append(node)
	node.set_script(script)
	add_child(node)
	var state: String = probe.probe_state()
	print("FAULT_STATE=", state)
	_check(node.has_method("kotlin_ping"), "F-f", "the fault script lost its table without a switch")
	_check(node.call("kotlin_ping") == "pong-fault", "F-f", "the baseline method did not answer")
	_check(str(script.instance_state(node.get_instance_id())).contains("script=FaultProbe"), "F-f",
		"the baseline state channel did not carry the class")
	_check(_value(state, "boundary=") == 0.0, "F-f", "an unarmed fault still reached a boundary: %s" % state)

# Each case owns its Script references through `scripts`, so the balance at cleanup depends only on `probe`.
func _load(path):
	var script = ResourceLoader.load(path)
	_check(script != null and is_instance_valid(script), "F-0", "%s did not load" % path)
	if script != null:
		scripts.append(script)
	return script

func _cleanup() -> void:
	for node in nodes:
		if node != null and is_instance_valid(node):
			remove_child(node)
			node.free()
	nodes = []
	await get_tree().process_frame
	await get_tree().process_frame
	scripts = []
	await get_tree().process_frame
	await get_tree().process_frame

	var tail: String = probe.probe_state()
	print("FAULT_TAIL_STATE=", tail)
	var alive := _value(tail, "instances_alive=")
	_check(_value(tail, "created=") == _value(tail, "freed=") + 1.0 + _value(tail, "base_live="), "F-z",
		"KotlinScript objects outlived the run: created=%d freed=%d base_live=%d" % [
			_value(tail, "created="), _value(tail, "freed="), _value(tail, "base_live=")])
	_check(alive == 0.0, "F-z", "script instances survived their nodes: %s" % tail)
	_check(_value(tail, "script_refs_held=") == 0.0, "F-z", "a Script reference was never dropped: %s" % tail)
	_check(_value(tail, "pending_release=") == 0.0, "F-z", "the deferred release queue never drained: %s" % tail)
	_check(_value(tail, "unbound=") == 0.0, "F-z", "a virtual answered without a class: %s" % tail)
	_check(_value(tail, "bind_miss=") == 0.0, "F-z", "a bind was refused: %s" % tail)

	print("FAULT_RESULT failures=", failures)
	get_tree().quit(1 if failures > 0 else 0)

func _check(condition: bool, case_id: String, detail: String) -> void:
	if not condition:
		failures += 1
		print("FAULT_FAIL ", case_id, ": ", detail)

func _value(state: String, key: String) -> float:
	var index := state.find(key)
	if index < 0:
		return -1.0
	return float(state.substr(index + key.length()).split(" ")[0])
