extends Node

# A5/#38 acceptance: a reference counted object whose reference crosses a thread.
#
# The ledger rule (spec 5quinquies) says every owned reference is registered under a script instance and goes
# back when that instance dies. What no earlier driver proved is the thread half of it: the reference can be
# *taken* on a WorkerThreadPool thread while its owner stays alive on the main thread, and it can be *given
# back* on either thread - including never, in which case siFree on the main thread has to settle an entry a
# worker created. T-b..T-e are those four combinations, and each case reads the engine's own answer
# (`RefCounted.get_reference_count`, `Godot.isAlive` through the script) rather than only the string Kotlin
# returned, so a bookkeeping bug in the binding cannot hide behind its own counter.
#
# `Thread.is_main_thread()` is recorded inside every task body: a case that silently ran on the main thread
# would prove nothing, so "the work really happened off-thread" is itself an assertion.

const THREAD_PATH := "res://scripts/thread_ref_store.kt"
const ROUNDS := 40
const HELD := 3

const CONCURRENT := 8
const CONCURRENT_ROUNDS := 50

var concurrent_owners := []
var concurrent_target = null
var concurrent_flags := []

var failures := 0
var store = null
var store_script = null

# Written by the task bodies, read only after wait_for_task_completion() returns.
var task_flags := []
var task_answers := []
var worker_target = null
var worker_owner = null

func _ready() -> void:
	print("THREADREF_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	store_script = ResourceLoader.load(THREAD_PATH)
	_check(store_script != null and store_script.get_class() == "KotlinScript", "T-a",
		"thread_ref_store.kt loaded as %s" % ("null" if store_script == null else store_script.get_class()))
	if store_script == null:
		_finish()
		return

	# T-a: the owner is a script instance on a reference counted Resource, alive on the main thread for the
	# whole run - that is the precondition the TODO line asks for.
	store = Resource.new()
	store.set_script(store_script)
	var head: String = await _settled()
	print("THREADREF_HEAD_STATE=", head)
	_check(_value(head, "instances_alive=") == 1.0, "T-a", "a Resource owner did not get a script instance: %s" % head)

	# T-b: take and return a reference entirely on a worker thread, 40 times. The object is created there too,
	# so nothing the main thread owns is touched while both are running.
	var base := await _settled()
	var base_objects: float = Performance.get_monitor(Performance.OBJECT_COUNT)
	task_flags.clear()
	task_answers.clear()
	var task := WorkerThreadPool.add_task(_worker_rounds.bind(ROUNDS))
	WorkerThreadPool.wait_for_task_completion(task)
	print("THREADREF_WORKER=rounds=", ROUNDS, " off_thread=", _all_off_thread(), " last=", task_answers.back())
	_check(_all_off_thread(), "T-b", "a worker task ran on the main thread: %s" % [task_flags])
	_check(task_answers.back() == "rounds=%d seed=%d born=1 owns=true died=1 alive=false" % [ROUNDS, ROUNDS - 1],
		"T-b", "the last worker round answered %s" % task_answers.back())
	var after_b := await _settled()
	print("THREADREF_AFTER_WORKER=", after_b)
	_check(_delta(base, after_b, "owned_open=") == float(ROUNDS), "T-b",
		"the worker took %d references instead of %d" % [int(_delta(base, after_b, "owned_open=")), ROUNDS])
	_check(_delta(base, after_b, "owned_released=") == float(ROUNDS), "T-b",
		"the worker gave back %d references instead of %d" % [int(_delta(base, after_b, "owned_released=")), ROUNDS])
	_check(_delta(base, after_b, "ref_take=") == _delta(base, after_b, "ref_release="), "T-b",
		"reference counts crossed while the engine calls did not: take=%d release=%d" % [
			int(_delta(base, after_b, "ref_take=")), int(_delta(base, after_b, "ref_release="))])
	_check(_value(after_b, "owned_live=") == 0.0, "T-b", "a worker-created reference stayed registered: %s" % after_b)
	_check(_value(after_b, "pending_release=") == 0.0, "T-b", "the deferred release queue did not drain: %s" % after_b)
	_check(Performance.get_monitor(Performance.OBJECT_COUNT) == base_objects, "T-b",
		"the worker loop left %d objects behind" % int(Performance.get_monitor(Performance.OBJECT_COUNT) - base_objects))

	# T-c: an object created on the main thread, references taken for it on a worker thread, and given back on
	# the main thread. The engine's own count is the witness for both directions.
	#
	# The task is deliberately *not* a bound Callable: `Callable.bind(object)` keeps a reference of its own for
	# as long as the pool holds the task, and that extra holder made the first reading of this case off by one.
	# The object is passed through a driver member instead, which is nulled the moment the task has joined.
	var target = LabelSettings.new()
	var base_c := await _settled()
	_check(int(target.get_reference_count()) == 1, "T-c", "GDScript did not hold exactly one reference: %d" % int(
		target.get_reference_count()))
	task_flags.clear()
	task_answers.clear()
	worker_target = target
	task = WorkerThreadPool.add_task(_hold_many)
	WorkerThreadPool.wait_for_task_completion(task)
	worker_target = null
	print("THREADREF_TAKEN_OFF_THREAD=", task_answers, " off_thread=", _all_off_thread())
	_check(_all_off_thread(), "T-c", "the holding task ran on the main thread: %s" % [task_flags])
	_check(int(target.get_reference_count()) == 1 + HELD, "T-c",
		"a worker thread took references the engine does not show: %d" % int(target.get_reference_count()))
	var back: String = store.call("kotlin_return_all")
	print("THREADREF_RETURNED_ON_MAIN=", back)
	_check(back == "released=%d died_here=0" % HELD, "T-c", "the main thread did not hand the references back cleanly: %s" % back)
	_check(int(target.get_reference_count()) == 1, "T-c", "returning left extra references: %d" % int(
		target.get_reference_count()))
	var after_c := await _settled()
	_check(_delta(base_c, after_c, "owned_released=") == float(HELD), "T-c",
		"the handover was not counted: %s" % after_c)
	_check(_value(after_c, "owned_live=") == 0.0, "T-c", "a returned reference stayed registered: %s" % after_c)
	target = null

	# T-d: the same take on a worker thread, never given back. The object has to survive GDScript dropping its
	# own reference and die exactly when the owning script instance does, which is the siFree path settling an
	# entry a worker made.
	var owner2 = Resource.new()
	owner2.set_script(store_script)
	var held_target = LabelSettings.new()
	var held_id: int = held_target.get_instance_id()
	worker_target = held_target
	worker_owner = owner2
	task = WorkerThreadPool.add_task(_keep_twice)
	WorkerThreadPool.wait_for_task_completion(task)
	_check(_all_off_thread(), "T-d", "the keeping task ran on the main thread: %s" % [task_flags])
	# Counters are per script instance, so the two keeps belong to owner2's totals, not the witness's.
	var owner2_totals: String = owner2.call("kotlin_totals")
	print("THREADREF_KEPT_OFF_THREAD=", task_answers, " owner_totals=", owner2_totals)
	_check(owner2_totals.contains("leaked=2 held=0"), "T-d",
		"the keeping instance does not report two taken references: %s" % owner2_totals)
	worker_target = null
	worker_owner = null
	held_target = null
	_check(store.call("kotlin_alive", held_id) == true, "T-d",
		"the object died even though a worker thread had taken %d references for a live owner" % HELD)
	var after_d := await _settled()
	_check(_value(after_d, "owned_live=") == 2.0, "T-d", "the two kept references are not both registered: %s" % after_d)
	owner2 = null
	_check(store.call("kotlin_alive", held_id) == false, "T-d",
		"siFree did not return the references a worker thread took: the object is still alive")
	var after_free := await _settled()
	print("THREADREF_AFTER_OWNER_FREE=", after_free)
	_check(_delta(after_d, after_free, "owned_dropped_on_free=") == 2.0, "T-d",
		"the owner died with %d unsettled entries instead of 2: %s" % [
			int(_delta(after_d, after_free, "owned_dropped_on_free=")), after_free])
	_check(_value(after_free, "owned_live=") == 0.0, "T-d", "a reference stayed live after its owner died: %s" % after_free)

	# T-e: the mirror image - taken on the main thread, given back on a worker thread.
	var target3 = LabelSettings.new()
	var held_str: String = store.call("kotlin_hold", target3)
	print("THREADREF_TAKEN_ON_MAIN=", held_str)
	_check(int(target3.get_reference_count()) == 2, "T-e", "the main-thread take is not visible to the engine: %d" % int(
		target3.get_reference_count()))
	task_flags.clear()
	task_answers.clear()
	task = WorkerThreadPool.add_task(_return_all)
	WorkerThreadPool.wait_for_task_completion(task)
	print("THREADREF_RELEASED_OFF_THREAD=", task_answers, " off_thread=", _all_off_thread())
	_check(_all_off_thread(), "T-e", "the release task ran on the main thread: %s" % [task_flags])
	_check(task_answers.back() == "released=1 died_here=0", "T-e", "the worker released what the main thread took? %s" % task_answers)
	_check(int(target3.get_reference_count()) == 1, "T-e", "an off-thread release did not reach the engine: %d" % int(
		target3.get_reference_count()))
	_check(_value(await _settled(), "owned_live=") == 0.0, "T-e", "an off-thread release stayed registered")
	target3 = null

	await _concurrent_case()

	# T-z: closing invariants for the whole run.
	var tail: String = await _settled()
	var totals: String = store.call("kotlin_totals")
	print("THREADREF_TAIL_STATE=", tail)
	print("THREADREF_TOTALS=", totals)
	_check(totals == "rounds=%d worker_died=%d kept=%d returned=%d leaked=0 held=0" % [ROUNDS, ROUNDS, HELD + 1, HELD + 1],
		"T-z", "the script's own counters disagree with the ledger: %s" % totals)
	_check(_value(tail, "owned_dropped_on_free=") == 2.0, "T-z", "unexpected dropped_on_free in %s" % tail)
	_check(_value(tail, "owned_live=") == 0.0, "T-z", "references outlived the run: %s" % tail)
	_check(_value(tail, "pending_release=") == 0.0, "T-z", "the deferred queue is not empty at the end: %s" % tail)
	_check(_value(tail, "ref_bind_fail=") == 0.0, "T-z", "a reference bind failed during the run: %s" % tail)
	_check(_value(tail, "boundary=") == 0.0, "T-z", "crossing threads opened an exception boundary: %s" % tail)
	_check(_value(tail, "instances_alive=") == 1.0, "T-z", "the second owner did not fully detach: %s" % tail)
	_check(_value(tail, "script_refs_held=") == _value(tail, "instances_alive="), "T-z",
		"script references do not match instances: %s" % tail)
	_check(store.call("kotlin_alive", held_id) == false, "T-z", "a worker-taken object survived its owner")
	_finish()

func _worker_rounds(count: int) -> void:
	task_flags.append(Thread.is_main_thread())
	for index in range(count):
		task_answers.append(store.call("kotlin_worker_round", index))

# T-f in its own function, so its owners and locals are gone when it returns and T-z sees only `store`.
func _concurrent_case() -> void:
	# T-f (P5-19, matrix 6.6): the same edges taken *concurrently*. Eight WorkerThreadPool tasks run at once, each
	# driving its own Kotlin owner: per round it takes a reference on ONE shared LabelSettings, gives it back, and
	# creates and drops a resource of its own. The engine's count on the shared object, the ledger and every owner's
	# own totals must all agree afterwards — a lost update in the binding's registry would show as a live entry, a
	# count that is not back to its base, or totals that do not add up.
	var shared = LabelSettings.new()
	concurrent_owners.clear()
	for i in CONCURRENT:
		var owner = Resource.new()
		owner.set_script(store_script)
		concurrent_owners.append(owner)
	concurrent_target = shared
	# Read after the member above took its own (legitimate) reference.
	var shared_base := int(shared.get_reference_count())
	concurrent_flags.resize(CONCURRENT)
	concurrent_flags.fill(true)
	var before_f := await _settled()
	var group := WorkerThreadPool.add_group_task(_concurrent_rounds, CONCURRENT, CONCURRENT, true)
	WorkerThreadPool.wait_for_group_task_completion(group)
	var after_f := await _settled()
	var off_thread := not concurrent_flags.has(true)
	print("THREADREF_CONCURRENT off_thread=", off_thread, " shared_count=", shared.get_reference_count(), " ledger=",
		after_f.get_slice("owned[", 1).get_slice("]", 0))
	_check(off_thread, "T-f", "a concurrent task ran on the main thread: %s" % [concurrent_flags])
	_check(int(shared.get_reference_count()) == shared_base, "T-f",
		"the shared object's count is %d after balanced concurrent take/give, not %d" % [int(shared.get_reference_count()), shared_base])
	var sums := 0
	for owner in concurrent_owners:
		var totals: String = owner.call("kotlin_totals")
		if totals != "rounds=%d worker_died=%d kept=%d returned=%d leaked=0 held=0" % [CONCURRENT_ROUNDS, CONCURRENT_ROUNDS, CONCURRENT_ROUNDS, CONCURRENT_ROUNDS]:
			_check(false, "T-f", "an owner's totals do not add up: %s" % totals)
		sums += 1
	_check(sums == CONCURRENT, "T-f", "only %d owners answered" % sums)
	_check(_value(after_f, "owned_live=") == _value(before_f, "owned_live="), "T-f", "concurrent edges left live ledger entries: %s" % after_f)
	_check(_value(after_f, "pending_release=") == 0.0 and _value(after_f, "ref_bind_fail=") == 0.0
		and _value(after_f, "ref_take_fail=") == _value(before_f, "ref_take_fail="), "T-f", "the concurrent run failed a bind or left releases pending: %s" % after_f)
	_check(_delta(before_f, after_f, "owned_open=") == float(CONCURRENT * CONCURRENT_ROUNDS * 2), "T-f",
		"expected %d ledger opens (a take and a worker round per round per task), got %d" % [CONCURRENT * CONCURRENT_ROUNDS * 2,
		int(_delta(before_f, after_f, "owned_open="))])
	concurrent_owners.clear()
	concurrent_target = null
	shared = null

func _concurrent_rounds(index: int) -> void:
	concurrent_flags[index] = Thread.is_main_thread()
	var owner = concurrent_owners[index]
	for round in CONCURRENT_ROUNDS:
		owner.call("kotlin_hold", concurrent_target)
		owner.call("kotlin_return_all")
		owner.call("kotlin_worker_round", round)

func _hold_many() -> void:
	task_flags.append(Thread.is_main_thread())
	for index in range(HELD):
		task_answers.append(store.call("kotlin_hold", worker_target))

func _keep_twice() -> void:
	task_flags.append(Thread.is_main_thread())
	task_answers.append(worker_owner.call("kotlin_keep", worker_target))
	task_answers.append(worker_owner.call("kotlin_keep", worker_target))

func _return_all() -> void:
	task_flags.append(Thread.is_main_thread())
	task_answers.append(store.call("kotlin_return_all"))

func _all_off_thread() -> bool:
	for flag in task_flags:
		if flag:
			return false
	return not task_flags.is_empty()

# probe_state() is a KotlinScript resource of its own, and the loader's construction references are only given
# back by the language `_frame` hook, so a single `process_frame` is not enough: take as many frames as needed
# and answer the last reading (a queue that never drains still fails the caller's assertion).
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
	return float(state.substr(index + key.length()).split(" ")[0])

func _delta(before: String, after: String, key: String) -> float:
	return _value(after, key) - _value(before, key)

func _check(condition: bool, case: String, detail: String) -> void:
	if not condition:
		failures += 1
		print("THREADREF_FAIL ", case, ": ", detail)

func _finish() -> void:
	print("THREADREF_RESULT failures=", failures)
	get_tree().quit(1 if failures > 0 else 0)
