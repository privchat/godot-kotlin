extends Node

# A5/#35 acceptance: reference counted objects across the Kotlin boundary.
#
# RefStore is a `: GodotScript()` class, so it attaches to a `Resource` instead of a node. That owner shape
# is the point: it is the first time this binding runs a script instance on a reference-counted object, and
# therefore the first time `refcount_incremented_func`/`refcount_decremented_func` fire for one of *our*
# classes rather than only for the probe in phase1d. R-f asserts the mirror image — a `: Node2D()` class
# refuses the same owner, which is the rule GDScript enforces in `_instance_create` too.
#
# Every case checks the engine's own answer and not only the string Kotlin returned. Liveness is read with
# `Godot.isAlive(id)` (i.e. `ObjectDB::get_instance`) rather than GDScript's `is_instance_valid()`, because
# 4.8-beta2's `VariantUtilityFunctions::is_instance_valid` returns false for any non-OBJECT Variant, so an
# `InstanceID` integer always reads as dead (core/variant/variant_utility.cpp:1134-1139) — measured, not
# inferred: `is_instance_valid()` on a live Node2D id answers false there while the object itself validates.
#
# R-e is the case a garbage-collected language layer handles and this one cannot: two instances each owning
# the other stay alive with nothing outside the loop holding them, so the acceptance breaks the edge from
# the side that is still reachable and then proves both objects go.

const REF_PATH := "res://scripts/ref_store.kt"
const PLAYER_PATH := "res://scripts/player.kt"

var failures := 0
var store = null
var store_script = null

func _ready() -> void:
	print("REFCOUNT_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	store_script = ResourceLoader.load(REF_PATH)
	_check(store_script != null and store_script.get_class() == "KotlinScript", "R-a",
		"ref_store.kt loaded as %s" % ("null" if store_script == null else store_script.get_class()))
	if store_script == null:
		_finish()
		return

	# R-a: a `: GodotScript()` class (base "Object") attaches to a Resource.
	store = Resource.new()
	store.set_script(store_script)
	_check(store.get_script() == store_script, "R-a", "the scripted resource lost its script")
	var head: String = _probe()
	print("REFCOUNT_HEAD_STATE=", head)
	_check(_value(head, "instances_alive=") == 1.0, "R-a", "a Resource owner did not get a script instance: %s" % head)
	_check(_value(head, "base_refused=") == 0.0, "R-a", "the base rule refused a legal owner: %s" % head)

	# R-b: the binding's own creation path for a reference counted class. The reference `ClassDB.instantiate`
	# hands to its Variant is taken before that Variant dies, so the script holds the only one left.
	var created: String = store.call("kotlin_create")
	print("REFCOUNT_CREATED=", created)
	_check(created.contains("class=LabelSettings"), "R-b", "instantiateRef answered %s" % created)
	_check(created.contains("count=1"), "R-b", "the created resource is not at one reference: %s" % created)
	_check(created.contains("owns=true"), "R-b", "the created wrapper does not own its reference: %s" % created)
	var created_tail: String = _probe()
	_check(_value(created_tail, "owned_open=") == 1.0, "R-b", "the taken reference was not registered: %s" % created_tail)
	var dropped: String = store.call("kotlin_release")
	_check(dropped == "released=true died=true alive=false", "R-b", "release answered %s" % dropped)
	var dropped_tail: String = _probe()
	_check(_value(dropped_tail, "owned_released=") == 1.0, "R-b", "the given-back reference was not counted: %s" % dropped_tail)
	_check(_value(dropped_tail, "owned_live=") == 0.0, "R-b", "a released reference stayed registered: %s" % dropped_tail)

	# R-c: a reference taken for a script instance keeps its object alive after every engine-side holder is
	# gone, and giving it back is what lets the engine delete it.
	var pin = LabelSettings.new()
	var pin_id = pin.get_instance_id()
	# GDScript hands the local's Variant over without copying it, so one reference is the whole outside world.
	_check(int(store.call("kotlin_count", pin)) == 1, "R-c", "the passed resource was not at one reference: %s" % [store.call("kotlin_count", pin)])
	var kept: String = store.call("kotlin_hold", pin)
	print("REFCOUNT_HELD=", kept)
	_check(kept.contains("owns=true") and kept.contains("alive=true"), "R-c", "retainFor answered %s" % kept)
	_check(int(_field(kept, "count=")) == 2, "R-c", "the resource is not at two references while Kotlin holds one: %s" % kept)
	pin = null
	_check(_alive(pin_id), "R-c", "the Kotlin-owned reference did not outlive the script-side holder")
	var released: String = store.call("kotlin_release")
	_check(released == "released=true died=true alive=false", "R-c", "release of the last reference answered %s" % released)
	_check(not _alive(pin_id), "R-c", "the resource the script owned survived its release")

	# R-d: the mirror case. A `RefCounted` parameter is a borrow, so a field that keeps the wrapper must not
	# keep the object, and reading it afterwards has to answer instead of raising.
	var temp = LabelSettings.new()
	var temp_id = temp.get_instance_id()
	var borrowed: String = store.call("kotlin_borrow", temp)
	_check(borrowed.contains("owns=false"), "R-d", "a borrowed wrapper claimed ownership: %s" % borrowed)
	temp = null
	_check(not _alive(temp_id), "R-d", "the borrowed argument pinned its object")
	var witness: String = store.call("kotlin_borrow_state")
	_check(witness == "borrowed_alive=false", "R-d", "the stale borrow answered %s" % witness)

	# R-e: the closed loop. Each instance owns a reference to the other, so dropping one GDScript handle
	# leaves both alive — nothing outside the loop can free them. Breaking one edge from the side that is
	# still reachable is the supported move, and it takes both objects down.
	var left = Resource.new()
	left.set_script(store_script)
	var right = Resource.new()
	right.set_script(store_script)
	var left_id = left.get_instance_id()
	var right_id = right.get_instance_id()
	_check(int(left.call("kotlin_link", right)) == 1, "R-e", "the first edge was not registered")
	_check(int(right.call("kotlin_link", left)) == 1, "R-e", "the second edge was not registered")
	right = null
	_check(_alive(right_id), "R-e", "the loop did not hold the object on its own")
	_check(_alive(left_id), "R-e", "the other endpoint went with it")
	var broken: String = left.call("kotlin_unlink")
	_check(broken.contains("edges_released=1"), "R-e", "unlink answered %s" % broken)
	_check(not _alive(right_id), "R-e", "releasing the edge left the loop alive")
	_check(_alive(left_id), "R-e", "the endpoint still held by GDScript died")
	left = null
	await get_tree().process_frame
	_check(not _alive(left_id), "R-e", "the scripted resource outlived its last reference")
	var loop_tail: String = _probe()
	print("REFCOUNT_LOOP_TAIL_STATE=", loop_tail)
	_check(_value(loop_tail, "owned_live=") == 0.0, "R-e", "an edge stayed registered after the loop broke: %s" % loop_tail)
	_check(_value(loop_tail, "owned_dropped_on_free=") == 1.0, "R-e",
		"dying instance did not return its owned reference: %s" % loop_tail)
	_check(_value(loop_tail, "ref_inc=") >= 2.0, "R-e", "refcount_incremented_func never fired for a scripted resource")
	_check(_value(loop_tail, "ref_dec=") >= 2.0, "R-e", "refcount_decremented_func never fired for a scripted resource")

	# R-f: the base rule from the other side. Player is `: Node2D()`, so the language has to refuse this
	# owner — the engine would happily call `_instance_create` and keep whatever answer comes back.
	var wrong = Resource.new()
	var player_script = ResourceLoader.load(PLAYER_PATH)
	wrong.set_script(player_script)
	_check(wrong.get_script() == null, "R-f", "a : Node2D() script attached to a Resource")
	var refused: String = _probe()
	print("REFCOUNT_REFUSED_STATE=", refused)
	_check(_value(refused, "base_refused=") == 1.0, "R-f", "the base refusal was not counted: %s" % refused)
	_check(_value(refused, "last_create_error=") == -5.0, "R-f", "the create error code is not -5: %s" % refused)
	_check(_value(refused, "instances_alive=") == 1.0, "R-f", "the refused owner got an instance anyway: %s" % refused)
	wrong = null
	player_script = null

	# R-g: the class checks at the argument boundary, in both directions.
	var probe_node := Node2D.new()
	add_child(probe_node)
	var as_node = _call1(store, "kotlin_take_node", store)
	_check(as_node == null, "R-g", "a scripted resource was accepted as a Node: %s" % str(as_node))
	var as_ref = _call1(store, "kotlin_count", probe_node)
	_check(as_ref == null, "R-g", "a Node was accepted as a RefCounted: %s" % str(as_ref))
	var named: String = store.call("kotlin_class_name", store)
	_check(named == "Resource", "R-g", "a scripted resource crossed the boundary as %s" % named)
	_check(str(store.call("kotlin_state")).contains("refstore"), "R-g", "the dispatcher stopped after two refusals")
	var argument_tail: String = _probe()
	_check(_value(argument_tail, "err_invalid_argument=") == 2.0, "R-g",
		"the refused arguments were not counted: %s" % argument_tail)
	probe_node.free()

	# R-h: everything the driver took comes back before the process ends.
	store = null
	store_script = null
	await get_tree().process_frame
	await get_tree().process_frame
	var tail: String = _probe()
	print("REFCOUNT_TAIL_STATE=", tail)
	_check(_value(tail, "instances_alive=") == 0.0, "R-h", "script instances outlived their owners: %s" % tail)
	_check(_value(tail, "owned_live=") == 0.0, "R-h", "a Kotlin reference was never given back: %s" % tail)
	_check(_value(tail, "owned_open=") == _value(tail, "owned_released=") + _value(tail, "owned_dropped_on_free="), "R-h",
		"the reference ledger does not balance: %s" % tail)
	_check(_value(tail, "owned_gone=") == 0.0, "R-h", "a reference was released twice: %s" % tail)
	_check(_value(tail, "script_refs_held=") == 0.0, "R-h", "a Script reference was left held: %s" % tail)
	_check(_value(tail, "pending_release=") == 0.0, "R-h", "the deferred release queue did not drain: %s" % tail)
	_check(_value(tail, "boundary=") == 0.0, "R-h", "a guarded boundary caught a Kotlin exception: %s" % tail)

	_finish()

func _finish() -> void:
	print("REFCOUNT_RESULT failures=", failures)
	get_tree().quit(1 if failures > 0 else 0)

func _alive(id: int) -> bool:
	# The engine's own live-object table, reached through the script so the check is not a Kotlin-side guess.
	return bool(store.call("kotlin_alive", id))

func _probe() -> String:
	# The probe is a KotlinScript object of its own and it dies here, so the counters R-h reads stay exact.
	var probe = KotlinScript.new()
	var state: String = probe.probe_state()
	return state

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

# A refused argument is a script error, and a script error exits the function that raised it, so each bad
# call goes through its own one-call frame (the rule phase1h H-b and fault_probe both measure).
func _call1(node, method: String, argument) -> Variant:
	return node.call(method, argument)

func _check(condition: bool, case: String, detail: String) -> void:
	if not condition:
		failures += 1
		print("REFCOUNT_FAIL ", case, ": ", detail)
