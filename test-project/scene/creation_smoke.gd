extends Node

# A3/#31 acceptance: engine objects created and released from Kotlin game code.
#
# Every case runs inside `player.kt`, so what is being proved is the API a script actually calls
# (`Godot.instantiate2D`, `addChild`, `free`, `name`, `parent`, `visible`), not a binding-internal helper.
# The driver re-reads the results from the GDScript side, because "Kotlin said it worked" and "Godot
# agrees" are different claims.
#
# C-g and C-q cover the two failure modes a creation API can create: an object freed twice, and an object
# never freed. C-n, C-o and C-p cover the object boundary: a parameter that is not the declared class, an
# argument whose object has already been freed, and a return value whose object died inside the script.
# The first must raise a Kotlin error at the boundary instead of touching deleted memory; the leak is
# measured against Godot's own live-object counter, so it cannot hide behind a passing string comparison;
# the last two must reach the engine as null rather than as a wrapper over freed memory.

const PLAYER_PATH := "res://scripts/player.kt"

var failures := 0
var actor = null
var player_script = null

func _ready() -> void:
	print("CREATION_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	player_script = ResourceLoader.load(PLAYER_PATH)
	_check(player_script != null and player_script.get_class() == "KotlinScript", "C-a",
		"player.kt loaded as %s" % ("null" if player_script == null else player_script.get_class()))
	if player_script == null:
		_finish()
		return

	actor = Node2D.new()
	actor.set_script(player_script)
	add_child(actor)
	_check(actor.get_child_count() == 0, "C-a", "the test node did not start empty")

	# A plain Node, never a Node2D: it is the object the declared-parameter checks have to tell apart.
	var plain = Node.new()
	add_child(plain)

	# C-b: create, name, place and parent three nodes from inside the script.
	var spawn: String = actor.call("kotlin_spawn", 3)
	_check(spawn == "children=3 first=spawn0", "C-b", "spawn answered %s" % spawn)
	_check(actor.get_child_count() == 3, "C-b", "Godot does not see the nodes Kotlin created")
	_check(actor.get_child(0).name == "spawn0", "C-b", "engine-side name mismatch")
	_check(actor.get_child(0).position == Vector2(0, 0), "C-b", "spawn0 position mismatch")
	_check(actor.get_child(2).position == Vector2(16, 0), "C-b", "spawn2 position mismatch")
	_check(actor.get_child(1).get_script() == null, "C-b", "a plain spawned node carries a script")

	# C-c: the hierarchy reads a wrapper performs on a live node.
	var info: String = actor.call("kotlin_child_info", 1)
	var expected_path: String = str(actor.get_path()) + "/spawn1"
	_check(info.contains("name=spawn1") and info.contains("parent=true") and info.contains("inside=true")
		and info.contains("path=" + expected_path), "C-c", "child info answered %s (expected path %s)" % [info, expected_path])

	# C-d: transform and visibility cross in both directions.
	var transform: String = actor.call("kotlin_transform")
	_check(transform.contains("rotation=0.5") and transform.contains("scale_x=2.0")
		and transform.contains("visible=false") and transform.contains("global_x=10.0"), "C-d",
		"transform answered %s" % transform)
	_check(is_equal_approx(actor.rotation, 0.5) and actor.scale == Vector2(2, 3)
		and not actor.visible and actor.position == Vector2(10, 20), "C-d",
		"Godot disagrees with the transform Kotlin reported")

	# C-e: removeChild detaches without deleting; the driver owns the orphan and frees it.
	var doomed = actor.get_child(0)
	var removed: String = actor.call("kotlin_remove_child", 0)
	_check(removed == "children=2 detached=true inside=false", "C-e", "remove answered %s" % removed)
	_check(actor.get_child_count() == 2 and doomed.get_parent() == null, "C-e", "the node stayed attached")
	doomed.free()

	# C-f: free deletes immediately, children and all.
	var freed: String = actor.call("kotlin_free_child", 0)
	_check(freed == "children=1 alive=false", "C-f", "free answered %s" % freed)
	_check(actor.get_child_count() == 1 and actor.get_child(0).name == "spawn2", "C-f",
		"Godot still lists a freed child")

	# C-g: 200 create/delete pairs with no parent involved must leave no object behind.
	var objects_before: float = Performance.get_monitor(Performance.OBJECT_COUNT)
	var orphans: String = actor.call("kotlin_orphans", 200)
	var objects_after: float = Performance.get_monitor(Performance.OBJECT_COUNT)
	_check(orphans == "orphans=200 stale=200 children=1", "C-g", "orphans answered %s" % orphans)
	_check(objects_after <= objects_before, "C-g",
		"live objects grew from %d to %d" % [int(objects_before), int(objects_after)])

	# C-h: a second free of the same handle is a Kotlin error, not a crash.
	var second: String = actor.call("kotlin_double_free")
	_check(second.contains("second=Godot object") and second.contains("alive=false"), "C-h",
		"double free answered %s" % second)
	_check(actor.call("kotlin_ping") == "pong", "C-h", "the runtime did not recover after the boundary error")

	# C-i: classes this API must refuse.
	var refcounted: String = actor.call("kotlin_spawn_refused", "Resource")
	_check(refcounted.contains("is RefCounted"), "C-i", "RefCounted-derived creation answered %s" % refcounted)
	var unknown: String = actor.call("kotlin_spawn_refused", "NoSuchKotlinClass")
	_check(unknown.contains("not an instantiable class"), "C-i", "unknown class answered %s" % unknown)
	var plain_node_2d: String = actor.call("kotlin_spawn_refused", "Node")
	_check(plain_node_2d == "created node2d=false", "C-i", "a plain Node answered %s" % plain_node_2d)
	# `ClassDB.instantiate("Object")` succeeds, so the only thing standing between it and a `Node` wrapper that
	# ptrcalls Node methods onto an object without them is this class test. The created object is destroyed on the
	# way out — C-g's orphan ledger is the proof, and the exit leak report is the harness's.
	var not_a_node: String = actor.call("kotlin_spawn_refused", "Object")
	_check(not_a_node.contains("is not a Node"), "C-i",
		"instantiate(\"Object\") promised a Node for a non-Node object: %s" % not_a_node)
	var wrong_dimension: String = actor.call("kotlin_spawn2d_refused", "Control")
	_check(wrong_dimension == "Control is not a Node2D", "C-i", "instantiate2D(Control) answered %s" % wrong_dimension)
	var sprite: String = actor.call("kotlin_spawn2d_refused", "Sprite2D")
	_check(sprite == "created as Node2D", "C-i", "instantiate2D(Sprite2D) answered %s" % sprite)

	# C-j: queue_free keeps the node alive until the frame ends.
	var pending: String = actor.call("kotlin_queue_free_last")
	_check(pending.contains("pending=true") and pending.contains("children=1"), "C-j",
		"queue_free answered %s" % pending)
	await get_tree().process_frame
	await get_tree().process_frame
	_check(actor.get_child_count() == 0, "C-j", "queue_free never ran: %d children left" % actor.get_child_count())

	# C-k: an object *return* value. The script parents the node it creates, so the returned reference is a
	# live child rather than an orphan the driver has to clean up.
	var made = actor.call("kotlin_make_child", "returned")
	_check(made != null and made.get_class() == "Node2D", "C-k", "kotlin_make_child answered %s" % [made])
	_check(made.get_parent() == actor and made.name == "returned", "C-k",
		"the returned node is not the child Kotlin said it parented")
	_check(actor.get_child_count() == 1, "C-k", "Godot does not see the returned child")

	# C-l: an object *argument*, read as the declared Node2D. The script moves it, so the check is not that
	# the call returned a string but that the same engine object changed.
	var taken: String = actor.call("kotlin_take_node", made)
	_check(taken.contains("name=returned") and taken.contains("self=false")
		and taken.contains("x=1.0") and taken.contains("alive=true"), "C-l",
		"kotlin_take_node answered %s" % taken)
	_check(made.position == Vector2(1, 2), "C-l", "the argument the script moved is not the node the driver passed")

	# C-m: identity, through the wrapper's id rather than through Kotlin object equality. Two wrappers of one
	# engine object are different Kotlin instances; `self=true` is the engine-side proof they name the same id.
	var self_seen: String = actor.call("kotlin_take_node", actor)
	_check(self_seen.contains("self=true"), "C-m", "passing the scripted node to itself answered %s" % self_seen)
	var any: String = actor.call("kotlin_take_any", plain)
	_check(any.contains("two_d=false") and any.contains("children=0"), "C-m",
		"a declared Node parameter answered %s" % any)

	# C-n: the argument checks that must refuse. A refusal is reported as a script error, which exits the
	# function that raised it, so every bad call goes through `_call1` — the one-call-per-frame rule phase1h
	# measured. A plain Node, a reference-counted resource and an explicit null are all not a Node2D.
	# Three calls, not a loop over an array: an array literal would be a local slot holding the loaded Script
	# until `_ready` returns, and C-q's object balance counts precisely that.
	var refusal_node = _call1(actor, "kotlin_take_node", plain)
	_check(refusal_node == null, "C-n", "kotlin_take_node accepted a plain Node: %s" % str(refusal_node))
	var refusal_script = _call1(actor, "kotlin_take_node", player_script)
	_check(refusal_script == null, "C-n", "kotlin_take_node accepted a Script resource: %s" % str(refusal_script))
	var refusal_nil = _call1(actor, "kotlin_take_node", null)
	_check(refusal_nil == null, "C-n", "kotlin_take_node accepted null: %s" % str(refusal_nil))
	var wrong_node = _call1(actor, "kotlin_take_any", player_script)
	_check(wrong_node == null, "C-n", "a non-Node passed to a Node parameter answered %s" % str(wrong_node))

	# C-o: a borrow whose object is gone. GDScript keeps the id in the Variant and clears the pointer, so the
	# honest answer is a refused argument, not a wrapper over freed memory.
	var gone = _call1(actor, "kotlin_make_child", "doomed")
	gone.free()
	var stale = _call1(actor, "kotlin_take_node", gone)
	_check(stale == null, "C-o", "a freed node was accepted as an argument: %s" % str(stale))

	# The dispatcher has to keep working after five refused arguments; the refusal count itself is asserted
	# from the tail, because every probe read is a live KotlinScript and C-q's object balance has to stay exact.
	_check(actor.call("kotlin_ping") == "pong", "C-o", "the runtime did not recover from the refused arguments")

	# C-p: a script that returns a wrapper whose object is already freed must reach the engine as null.
	var returned_dead = actor.call("kotlin_free_and_return")
	_check(returned_dead == null, "C-p", "a freed node crossed back as %s" % str(returned_dead))

	# C-q: release everything, then re-read the counters the same way the other drivers do.
	plain.free()
	plain = null
	actor.free()
	actor = null
	await get_tree().process_frame
	await get_tree().process_frame
	player_script = null
	await get_tree().process_frame
	await get_tree().process_frame
	await get_tree().process_frame
	await get_tree().process_frame

	var script_probe = KotlinScript.new()
	var tail: String = script_probe.probe_state()
	print("CREATION_TAIL_STATE=", tail)
	script_probe = null
	await get_tree().process_frame
	await get_tree().process_frame

	# Five refused arguments and nothing else: Node, KotlinScript, Nil, KotlinScript-for-a-Node-parameter and
	# a freed node. Each one is the dispatcher's own count, so an acceptance that only looked like null on the
	# GDScript side cannot pass unnoticed.
	_check(_value(tail, "err_invalid_argument=") == 5.0, "C-q",
		"the refused object arguments were not counted: %s" % tail)
	_check(_value(tail, "instances_alive=") == 0.0, "C-q", "script instances outlived their nodes: %s" % tail)
	_check(_value(tail, "instance_create=") == 1.0, "C-q", "instance_create is not 1: %s" % tail)
	_check(_value(tail, "instance_free=") == 1.0, "C-q", "instance_free is not 1: %s" % tail)
	_check(_value(tail, "script_refs_held=") == 0.0, "C-q", "a Script reference was never dropped: %s" % tail)
	_check(_value(tail, "unbound=") == 0.0, "C-q", "a virtual answered without a class: %s" % tail)
	_check(_value(tail, "created=") == _value(tail, "freed=") + 1.0 + _value(tail, "base_live="), "C-q",
		"KotlinScript objects leaked: created=%d freed=%d base_live=%d" % [
			_value(tail, "created="), _value(tail, "freed="), _value(tail, "base_live=")])

	_finish()

func _finish() -> void:
	print("CREATION_RESULT failures=", failures)
	get_tree().quit(1 if failures > 0 else 0)

func _value(state: String, key: String) -> float:
	var index := state.find(key)
	if index < 0:
		return -1.0
	var rest := state.substr(index + key.length())
	return float(rest.split(" ")[0])

# A refused argument is a script error, and a script error exits the function that raised it. One bad
# call per frame keeps the rest of the cases running (phase1h H-b).
func _call1(node, method: String, argument) -> Variant:
	return node.call(method, argument)

func _script_probe() -> String:
	# The probe is RefCounted, so it is released when this returns and the counters C-q reads stay balanced.
	var probe = KotlinScript.new()
	var state: String = probe.probe_state()
	return state

func _check(condition: bool, case: String, detail: String) -> void:
	if not condition:
		failures += 1
		print("CREATION_SMOKE_FAIL ", case, ": ", detail)
