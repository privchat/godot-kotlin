extends Node

# A5 acceptance: repeated creation and destruction leaves nothing behind.
#
# The claim this file has to earn is not "one cycle works" — closure_probe and refcount_probe already prove that —
# but "a thousand cycles do not accumulate". Every case therefore measures a *delta* against a baseline snapshot of
# the engine's own ledgers (`conn_*`, `owned_*`, `refcount[...]`, instance counts) plus Godot's object counters, and
# a delta that fails to return to its start is a leak whatever the strings say.
#
# Two of the loops run from inside Kotlin (`stress_store.kotlin_round`, `kotlin_orphans`) because the API a game
# calls is the one that must be safe to repeat; the script-instance loop runs from GDScript (`set_script` then
# `free`) because that is how a scene actually attaches and drops a script. S-f and S-g are the only cases that read
# process
# memory rather than a ledger: `ps` RSS of our own pid and Godot's `MEMORY_STATIC` monitor, both bounded.

const STRESS_PATH := "res://scripts/stress_store.kt"
const PLAYER_PATH := "res://scripts/player.kt"

const ROUNDS := 200
const INSTANCE_CYCLES := 100
const ORPHANS := 200
const OPENED := 8
# A stress loop that leaks a Variant or a Kotlin object per round would grow by hundreds of bytes per cycle; these
# bounds are deliberately loose enough to absorb allocator noise and tight enough that a real leak cannot hide.
# RSS_GROWTH_LIMIT_KIB covers a full warmed run including the driver's own probe and `ps` traffic, LOOP_RSS_LIMIT_KIB
# covers a window in which the driver does nothing but call the script (see S-f).
const RSS_GROWTH_LIMIT_KIB := 8192
const LOOP_RSS_LIMIT_KIB := 1024
const STATIC_GROWTH_LIMIT := 4194304

var failures := 0
var store = null
var actor = null

func _ready() -> void:
	print("STRESS_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	var stress_script = ResourceLoader.load(STRESS_PATH)
	var player_script = ResourceLoader.load(PLAYER_PATH)
	_check(stress_script != null and player_script != null, "S-a", "a driver script did not load")
	if stress_script == null or player_script == null:
		_finish()
		return

	# Measure the same lifecycle twice with fresh owners. The first pass also faults in
	# native code and initializes the allocator. Both passes enforce all ledger, static
	# memory and isolated-loop checks. Only the warmed pass measures whole-run RSS.
	for phase in ["cold", "steady"]:
		print("STRESS_PHASE=", phase)
		await _exercise(stress_script, player_script, phase == "steady")
		store.free()
		actor.free()
		var drained := _probe()
		for key in ["instances_alive=", "script_refs_held=", "conn_live=", "owned_live=", "pending_release="]:
			_check(_value(drained, key) == 0.0, "S-z", "driver teardown left " + key + str(_value(drained, key)))
	_finish()

func _exercise(stress_script, player_script, steady: bool) -> void:
	actor = Node2D.new()
	actor.set_script(player_script)
	add_child(actor)
	store = Node.new()
	store.set_script(stress_script)
	add_child(store)
	_check(store.call("kotlin_host", actor) == "hosted=true", "S-a", "the emitter was not accepted")

	var base: String = _probe()
	print("STRESS_BASE=", _fields(base))
	var base_objects: float = Performance.get_monitor(Performance.OBJECT_COUNT)
	var base_nodes: float = Performance.get_monitor(Performance.OBJECT_NODE_COUNT)
	var base_static: float = Performance.get_monitor(Performance.MEMORY_STATIC)
	var base_rss: float = _rss_kib()
	print("STRESS_BASE_METRICS=", "objects=", base_objects, " nodes=", base_nodes, " static=", base_static, " rss=", base_rss)

	# S-b: the full lifecycle, ROUNDS times. Each round creates and frees a node, takes and releases a reference,
	# connects, calls and disconnects a closure, so the arithmetic below also proves every closure ran with its
	# own capture rather than being silently dropped.
	var rounds_expected_total := 0
	for index in range(ROUNDS):
		rounds_expected_total += 2 * index
		var answer: String = store.call("kotlin_round", index)
		if index == 0 or index == ROUNDS - 1:
			print("STRESS_ROUND_", index, "=", answer)
		_check(answer.contains("alive=false"), "S-b", "round %d left its node alive: %s" % [index, answer])
	var after_rounds: String = _probe()
	var totals: String = store.call("kotlin_totals")
	_check(totals == "rounds=%d nodes=%d refs=%d died=%d conns=%d hits=%d total=%d" % [
		ROUNDS, ROUNDS, ROUNDS, ROUNDS, ROUNDS, ROUNDS, rounds_expected_total,
	], "S-b", "the script's own counters answered %s" % totals)
	_check(_delta(base, after_rounds, "conn_created=") == float(ROUNDS), "S-b",
		"conn_created delta is %s after %d rounds: %s" % [_delta_s(base, after_rounds, "conn_created="), ROUNDS, after_rounds])
	_check(_delta(base, after_rounds, "conn_disconnected=") == float(ROUNDS), "S-b",
		"conn_disconnected delta is %s: %s" % [_delta_s(base, after_rounds, "conn_disconnected="), after_rounds])
	_check(_delta(base, after_rounds, "conn_calls=") == float(ROUNDS), "S-b",
		"conn_calls delta is %s: %s" % [_delta_s(base, after_rounds, "conn_calls="), after_rounds])
	_check(_delta(base, after_rounds, "owned_open=") == float(ROUNDS), "S-b",
		"owned_open delta is %s: %s" % [_delta_s(base, after_rounds, "owned_open="), after_rounds])
	_check(_delta(base, after_rounds, "owned_released=") == float(ROUNDS), "S-b",
		"owned_released delta is %s: %s" % [_delta_s(base, after_rounds, "owned_released="), after_rounds])
	_check(_delta(base, after_rounds, "conn_live=") == 0.0, "S-b", "connections stayed live: %s" % after_rounds)
	_check(_delta(base, after_rounds, "owned_live=") == 0.0, "S-b", "owning references stayed live: %s" % after_rounds)
	_check(_connections(actor) == 0.0, "S-b", "Godot still lists %d connections" % int(_connections(actor)))

	# S-c: script instances, which is the loop a scene does when it swaps scripts or frees a unit. `instance_create`
	# and `instance_free` are the pair here — `created`/`freed` counts Script *resources*, which every `_probe()`
	# itself bumps, so it would prove nothing about the units.
	var alive_before: float = _value(after_rounds, "instances_alive=")
	for index in range(INSTANCE_CYCLES):
		var unit = Node2D.new()
		unit.set_script(stress_script)
		add_child(unit)
		var state: String = unit.call("kotlin_state")
		if index == 0:
			print("STRESS_INSTANCE_0=", state)
		unit.free()
	var after_instances: String = _probe()
	_check(_delta(after_rounds, after_instances, "instance_create=") == float(INSTANCE_CYCLES), "S-c",
		"instance_create delta is %s after %d cycles: %s" % [
			_delta_s(after_rounds, after_instances, "instance_create="), INSTANCE_CYCLES, after_instances])
	_check(_delta(after_rounds, after_instances, "instance_free=") == float(INSTANCE_CYCLES), "S-c",
		"instance_free delta is %s: %s" % [_delta_s(after_rounds, after_instances, "instance_free="), after_instances])
	_check(_value(after_instances, "instances_alive=") == alive_before, "S-c",
		"live script instances went from %d to %d" % [int(alive_before), int(_value(after_instances, "instances_alive="))])

	# S-d: churn on the creation path alone, from Kotlin, with nothing else in the round.
	var orphans: String = store.call("kotlin_orphans", ORPHANS)
	_check(orphans == "orphans=%d stale=0" % ORPHANS, "S-d", "orphan churn answered %s" % orphans)

	# S-e: the unbalanced loop. Eight closures are opened and none is disconnected; the *owner* is freed instead,
	# which is the teardown `siFree` owns. This is the case that would leak a Callable reference per round if the
	# owner-side release path were wrong, so it is repeated, not done once.
	var temp = Node.new()
	temp.set_script(stress_script)
	add_child(temp)
	temp.call("kotlin_host", actor)
	var before_opened: String = _probe()
	var opened_answer: String = temp.call("kotlin_open", OPENED)
	_check(opened_answer.contains("opened=%d" % OPENED), "S-e", "connect loop answered %s" % opened_answer)
	_check(_connections(actor) == float(OPENED), "S-e", "Godot lists %d of the %d expected" % [int(_connections(actor)), OPENED])
	temp.free()
	var after_opened: String = _probe()
	_check(_delta(before_opened, after_opened, "conn_dropped_on_free=") == float(OPENED), "S-e",
		"dropped_on_free delta is %s: %s" % [_delta_s(before_opened, after_opened, "conn_dropped_on_free="), after_opened])
	_check(_delta(before_opened, after_opened, "conn_live=") == 0.0, "S-e", "the freed owner left live connections: %s" % after_opened)
	_check(_connections(actor) == 0.0, "S-e", "Godot still lists %d connections after the owner died" % int(_connections(actor)))

	# S-f: does the loop itself grow memory? Measured on its own, with nothing else in the window: no ledger probe
	# and no `ps` call between the two readings, because both turned out to move RSS by megabytes while the rounds
	# moved it by kilobytes. 4.8-beta2 measured this way: 400 extra rounds cost under a KiB each, and the same
	# growth appeared whether the loop ran 200 or 1000 times, so what remains is warm-up, not accumulation.
	var loop_rss: float = _rss_kib()
	var loop_static: float = Performance.get_monitor(Performance.MEMORY_STATIC)
	for index in range(ROUNDS * 2):
		store.call("kotlin_round", index)
	var loop_rss_after: float = _rss_kib()
	var loop_static_after: float = Performance.get_monitor(Performance.MEMORY_STATIC)
	print("STRESS_LOOP_ONLY=", int(ROUNDS * 2), " rounds rss_kib=", loop_rss_after - loop_rss,
		" static=", loop_static_after - loop_static, " totals=", store.call("kotlin_totals"))
	_check(loop_rss_after - loop_rss < float(LOOP_RSS_LIMIT_KIB), "S-f",
		"%d rounds alone grew resident memory by %d KiB" % [ROUNDS * 2, int(loop_rss_after - loop_rss)])
	_check(loop_static_after - loop_static < float(LOOP_RSS_LIMIT_KIB) * 4.0, "S-f",
		"%d rounds alone grew Godot static memory by %d bytes" % [ROUNDS * 2, int(loop_static_after - loop_static)])
	_check(store.call("kotlin_totals").contains("rounds=%d" % (ROUNDS * 3)), "S-f",
		"the second batch did not run: %s" % store.call("kotlin_totals"))

	# S-g: process memory for the run as a whole, the part no ledger can hide. The bound is generous because the
	# readings include the probe and `ps` traffic above; S-f is the case that isolates the loop. The frame wait is
	# bounded rather than guessed: the loader's construction references are given back by the language `_frame`
	# hook, which the engine reaches some time after `process_frame` is emitted, so the driver takes as many frames
	# as it needs and then asserts — a queue that never drains still fails here.
	for index in range(8):
		if _value(_probe(), "pending_release=") == 0.0:
			break
		await get_tree().process_frame
	var final_state: String = _probe()
	var final_objects: float = Performance.get_monitor(Performance.OBJECT_COUNT)
	var final_nodes: float = Performance.get_monitor(Performance.OBJECT_NODE_COUNT)
	var final_static: float = Performance.get_monitor(Performance.MEMORY_STATIC)
	var final_rss: float = _rss_kib()
	print("STRESS_METRICS=", "objects=", final_objects - base_objects, " nodes=", final_nodes - base_nodes,
		" static=", final_static - base_static, " rss_kib=", final_rss - base_rss,
		" pending_release=", _value(final_state, "pending_release="))
	if steady:
		_check(final_rss - base_rss < float(RSS_GROWTH_LIMIT_KIB), "S-g",
			"resident memory grew by %d KiB over %d cycles" % [int(final_rss - base_rss), ROUNDS + INSTANCE_CYCLES + ORPHANS])
	_check(final_static - base_static < float(STATIC_GROWTH_LIMIT), "S-g",
		"Godot static memory grew by %d bytes" % int(final_static - base_static))
	_check(final_nodes == base_nodes, "S-g", "the tree holds %d more nodes than at the start" % int(final_nodes - base_nodes))

	# S-z: the closing invariants — the ledger must be internally consistent, not merely small.
	_check(_value(final_state, "pending_release=") == 0.0, "S-z", "the deferred release queue did not drain: %s" % final_state)
	_check(_value(final_state, "ref_bind_fail=") == 0.0, "S-z", "a reference bind failed during the loops: %s" % final_state)
	_check(_value(final_state, "conn_live=") == 0.0, "S-z", "connections are still live: %s" % final_state)
	_check(_value(final_state, "owned_live=") == 0.0, "S-z", "owning references are still live: %s" % final_state)
	_check(_value(final_state, "instances_alive=") == 2.0, "S-z",
		"the two driver instances should be all that is alive: %s" % final_state)
	# Every live instance holds exactly one pinned reference to its Script, so the two counters have to agree; a
	# loop that leaked a StableRef would show up as held > alive.
	_check(_value(final_state, "script_refs_held=") == _value(final_state, "instances_alive="), "S-z",
		"pinned Script references (%d) do not match live instances (%d): %s" % [
			int(_value(final_state, "script_refs_held=")), int(_value(final_state, "instances_alive=")), final_state])
	_check(_value(final_state, "conn_open=") == _value(final_state, "conn_disconnected=") + _value(final_state, "conn_dropped_on_free="),
		"S-z", "opened connections do not add up: %s" % _conn_text(final_state))
	_check(_value(final_state, "conn_created=") == _value(final_state, "conn_open=") + _value(final_state, "conn_refused_connect="),
		"S-z", "created connections do not add up: %s" % _conn_text(final_state))
	_check(_value(final_state, "conn_engine_freed=") == _value(final_state, "conn_created="), "S-z",
		"Callables outlived their connections: %s" % _conn_text(final_state))
	_check(_value(final_state, "boundary=") == 0.0, "S-z", "a stress round threw: %s" % final_state)
	print("STRESS_TAIL_STATE=", final_state)

func _connections(target) -> float:
	return float(target.get_signal_connection_list("kotlin_damaged").size())

func _probe() -> String:
	var probe = KotlinScript.new()
	return probe.probe_state()

func _rss_kib() -> float:
	# Our own process, read the way an operator would: `ps` reports resident set size in KiB on macOS. A stress
	# loop that leaks engine Variants or Kotlin objects shows up here and in nowhere else, because every ledger
	# this binding keeps could still balance while the allocator grows.
	var output: Array = []
	var arguments := PackedStringArray(["-o", "rss=", "-p", str(OS.get_process_id())])
	if OS.execute("/bin/ps", arguments, output) != 0 or output.is_empty():
		push_warning("stress_probe: could not read resident memory")
		return 0.0
	return float(str(output[0]).strip_edges())

func _delta(before: String, after: String, key: String) -> float:
	return _value(after, key) - _value(before, key)

func _delta_s(before: String, after: String, key: String) -> String:
	return str(_delta(before, after, key))

func _value(state: String, key: String) -> float:
	var index := state.find(key)
	if index < 0:
		return -1.0
	var rest := state.substr(index + key.length())
	return float(rest.split(" ")[0])

func _fields(state: String) -> String:
	return "created=%d freed=%d instances_alive=%d %s" % [
		int(_value(state, "created=")), int(_value(state, "freed=")),
		int(_value(state, "instances_alive=")), _conn_text(state),
	]

func _conn_text(state: String) -> String:
	var index := state.find("conn[")
	if index < 0:
		return "conn[missing]"
	var rest := state.substr(index)
	var stop := rest.find("]")
	return rest.substr(0, stop + 1)

func _finish() -> void:
	print("STRESS_RESULT failures=", failures)
	# P5-33 — the same closing ledger the product runs read (seven cells, all zero), so this scene can run inside
	# the exported Debug and Release products as well as on the desktop.
	preload("res://scene/probe_result.gd").finish(get_tree(), "stress_probe", failures)

func _check(condition: bool, case: String, detail: String) -> void:
	if not condition:
		failures += 1
		print("STRESS_FAIL ", case, ": ", detail)
