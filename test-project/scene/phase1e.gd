extends Node

# M2 spike 3 acceptance driver — language semantics: dispatch by the script's own method table.
#
# Spike 2 proved the engine can attach a Kotlin-owned Script and reach Kotlin with NOTIFICATION_READY.
# This driver proves the other half of M2-A: the method names live in `Player`'s table
# (binding/.../KotlinScriptMethods.kt), not in the C-facing callbacks, so
#  * `has_method` / `call` answer from the table, per script instance,
#  * the engine's ready notification dispatches `override fun _ready()` on the *Player* object,
#  * two nodes sharing one KotlinScript hold two independent state objects,
#  * arguments cross the boundary as engine Variants and land in the right instance.
#
# Two independent read-back channels make that provable: `node.call("kotlin_state")` goes through the
# script instance, `script.instance_state(node.get_instance_id())` goes through the class-level registry.

var failures := 0

func _ready() -> void:
	print("PHASE1E_BEGIN godot=", Engine.get_version_info().get("string", "?"))

	# S3-a: the class-level `_has_method` answers from the table, not from a fixed pair of names
	var script = KotlinScript.new()
	_check(script != null and is_instance_valid(script), "S3-a", "KotlinScript.new() produced nothing")
	if script == null:
		_finish()
		return
	_check(script.kotlin_bind_class("Player"), "S3-a", "kotlin_bind_class(Player) refused")
	_check(script.has_script_method("_ready"), "S3-a", "the table did not declare _ready")
	_check(script.has_script_method("kotlin_ping"), "S3-a", "the table did not declare kotlin_ping")
	_check(not script.has_script_method("teleport"), "S3-a", "_has_method answered for a name no table declares")
	var state0: String = script.probe_state()
	print("PHASE1E_STATE_BEFORE=", state0)
	_check(_counter(state0, "table_hits=") == 0.0, "S3-a", "a dispatch happened before any instance existed")
	_check(_counter(state0, "instances_alive=") == 0.0, "S3-a", "the state registry was not empty at start")

	# S3-b: one script object, two nodes => two independent Kotlin state objects
	var a = Node2D.new()
	a.set_script(script)
	var b = Node2D.new()
	b.set_script(script)
	add_child(a)
	add_child(b)
	var sa: String = a.call("kotlin_state")
	var sb: String = b.call("kotlin_state")
	print("PHASE1E_A=", sa)
	print("PHASE1E_B=", sb)
	_check(sa != sb, "S3-b", "two instances reported identical state")
	_check(sa.contains("script=Player"), "S3-b", "state did not come from the Player script class: %s" % sa)
	# The point of the spike: the engine's NOTIFICATION_READY ran Player's override, not a shim.
	_check(sa.contains("tag=player-ready"), "S3-b", "_ready override never ran on instance A: %s" % sa)
	_check(sb.contains("tag=player-ready"), "S3-b", "_ready override never ran on instance B: %s" % sb)
	_check(sa.contains("ready=1") and sb.contains("ready=1"), "S3-b", "ready was counted across instances: %s / %s" % [sa, sb])
	var state1: String = script.probe_state()
	print("PHASE1E_STATE_TWO=", state1)
	_check(_counter(state1, "instances_alive=") == 2.0, "S3-b", "the registry does not hold two instances")
	_check(_counter(state1, "instance_create=") == 2.0, "S3-b", "_instance_create did not run per node")
	_check(_counter(state1, "ready=") == 2.0, "S3-b", "NOTIFICATION_READY did not reach both instances")
	# The engine calls the virtual itself (`Node::_notification(NOTIFICATION_READY)` runs
	# `GDVIRTUAL_CALL(_ready)`), so exactly one `_ready` hit per node must be on the record here —
	# before this driver ever named the method.
	var hits1: Dictionary = _hits(state1)
	print("PHASE1E_HITS=", hits1)
	_check(hits1.get("_ready", 0.0) == 2.0, "S3-b", "the engine did not dispatch _ready once per instance: %s" % hits1)
	_check(hits1.get("kotlin_state", 0.0) == 2.0, "S3-b", "the driver's own calls did not reach the table: %s" % hits1)

	# S3-c: the registry channel agrees with the dispatch channel
	var ia: int = a.get_instance_id()
	var ib: int = b.get_instance_id()
	var ra: String = script.instance_state(ia)
	var rb: String = script.instance_state(ib)
	print("PHASE1E_REGISTRY=", ra, " ", rb)
	_check(ra == sa, "S3-c", "registry and script-instance state disagree for A")
	_check(rb == sb, "S3-c", "registry and script-instance state disagree for B")
	_check(script.instance_state(424242) == "missing", "S3-c", "an unknown owner id did not read as missing")

	# S3-d: arguments cross as engine Variants and land in the instance they belong to
	_check(a.call("kotlin_bump", 3) == "bumps=3", "S3-d", "kotlin_bump did not read its int argument")
	_check(a.call("kotlin_bump", 4) == "bumps=7", "S3-d", "the second bump did not accumulate in A")
	_check(a.call("kotlin_state").contains("bumps=7"), "S3-d", "A lost its own bumps total")
	_check(b.call("kotlin_state").contains("bumps=0"), "S3-d", "A's bumps leaked into B: %s" % b.call("kotlin_state"))
	var state2: String = script.probe_state()
	print("PHASE1E_STATE_BUMP=", state2)
	_check(_counter(state2, "arg_reads=") >= 2.0, "S3-d", "no Variant argument was ever extracted (get_variant_to_type_constructor)")
	# `dispatch_error` is not zero on this path any more, and that is the spike-5 fix rather than a
	# regression: `Object::callp` asks the script instance for `call`/`get_instance_id`/`_enter_tree`
	# before it consults ClassDB (core/object/object.cpp:883), and every one of those negative answers is
	# now counted honestly instead of being reported as a successful call. What has to hold is that the
	# misses belong to names the script does *not* declare and that no argument- or arity-kind error
	# appeared — this driver only ever makes well-formed calls.
	_check(_miss(state2, "kotlin_bump") == 0.0 and _miss(state2, "kotlin_state") == 0.0, "S3-d",
		"a declared method failed to dispatch: %s" % _text(state2, "miss_names="))
	_check(_counter(state2, "err_invalid_argument=") == 0.0 and _counter(state2, "err_too_few=") == 0.0
		and _counter(state2, "err_too_many=") == 0.0, "S3-d", "the table reported an argument error unprompted")
	_check(_counter(state2, "dispatch_error=") == _counter(state2, "err_invalid_method="), "S3-d",
		"dispatch_error is not the sum of the per-kind counters")
	_check(_counter(state2, "table_hits=") >= 6.0, "S3-d", "too few calls reached the table")

	# S3-e: `has_method` and `to_string` are instance-level and table-driven
	_check(a.has_method("kotlin_state"), "S3-e", "Object.has_method() did not consult the instance table")
	_check(not a.has_method("teleport"), "S3-e", "Object.has_method() matched a name the table does not declare")
	_check(not a.has_method("probe_state"), "S3-e", "the class-level probe leaked into the instance table")
	var ta: String = str(a)
	var tb: String = str(b)
	print("PHASE1E_TOSTRING=", ta, " | ", tb)
	_check(ta != tb, "S3-e", "to_string_func returned the same text for both instances")
	_check(ta.contains("#" + str(ia)), "S3-e", "to_string_func did not see instance A's state: %s" % ta)

	# S3-f: the explicit call path reaches the same table entry as the notification path
	var before: String = a.call("kotlin_state")
	a.call("_ready")
	var after: String = a.call("kotlin_state")
	print("PHASE1E_EXPLICIT=", before, " -> ", after)
	_check(after.contains("ready=2"), "S3-f", "calling _ready through the table did not reach the same object: %s" % after)
	_check(after.contains("tag=player-ready"), "S3-f", "the explicit call bypassed the Player override: %s" % after)

	# S3-g: detaching one instance must not disturb the other
	b.set_script(null)
	var state3: String = script.probe_state()
	print("PHASE1E_STATE_DETACH=", state3)
	_check(_counter(state3, "instances_alive=") == 1.0, "S3-g", "the registry kept a detached instance")
	_check(_counter(state3, "instance_free=") == 1.0, "S3-g", "free_func did not run for the detached node")
	_check(script.instance_state(ib) == "missing", "S3-g", "B's state outlived its script instance")
	_check(a.call("kotlin_state").contains("bumps=7"), "S3-g", "A lost state when B detached")
	b.free()

	# S3-h: `ref_get_object` on the engine-owned `Ref<Script>` slot — the read direction spike 2 left open
	var base_script: Script = script.get_base_script()
	_check(base_script != null and is_instance_valid(base_script), "S3-h", "get_base_script() lost the Kotlin Ref")
	var state4: String = script.probe_state()
	print("PHASE1E_STATE_REF=", state4)
	_check(_counter(state4, "ref_empty=") >= 1.0, "S3-h", "ref_get_object never confirmed the slot arrived empty")
	_check(_counter(state4, "ref_hit=") == 1.0, "S3-h", "ref_get_object never read back what ref_set_object wrote: %s" % state4)
	base_script = null

	# S3-i: the deliberate negative lookups are on the record, and nothing straddled a freed instance
	var final_state: String = script.probe_state()
	print("PHASE1E_STATE_FINAL=", final_state)
	_check(_counter(final_state, "table_miss=") >= 4.0, "S3-i", "the negative lookups never reached the table")
	_check(_counter(final_state, "null_instance=") == 0.0, "S3-i", "a callback arrived with freed instance data")
	_check(_counter(final_state, "instance_create_fail=") == 0.0, "S3-i", "instance creation failed")
	# Same reasoning as S3-d, plus the negative-lookup histogram has to stay engine-only: every miss name
	# here (`call`, `has_method`, `_enter_tree`, `get_instance_id`, `set_script`) is a method the *base*
	# object owns, so answering "no" is correct. A declared name appearing in it would mean the table lost
	# a method, and a non-method error kind would mean a call the driver never made.
	_check(_miss(final_state, "kotlin_bump") == 0.0 and _miss(final_state, "kotlin_state") == 0.0
		and _miss(final_state, "_ready") == 0.0, "S3-i",
		"a declared method failed to dispatch: %s" % _text(final_state, "miss_names="))
	_check(_counter(final_state, "err_invalid_argument=") == 0.0
		and _counter(final_state, "err_too_few=") == 0.0 and _counter(final_state, "err_too_many=") == 0.0,
		"S3-i", "the table reported an argument error unprompted")
	_check(_counter(final_state, "dispatch_error=") == _counter(final_state, "err_invalid_method="),
		"S3-i", "dispatch_error is not the sum of the per-kind counters")
	a.set_script(null)
	a.free()
	var teardown: String = script.probe_state()
	print("PHASE1E_STATE_TEAR_DOWN=", teardown)
	_check(_counter(teardown, "instances_alive=") == 0.0, "S3-i", "the state registry did not drain")
	_check(_counter(teardown, "instance_free=") == 2.0, "S3-i", "an instance never got its free_func")
	# `hits=` now comes from the script's own method body, so it measures the table from the inside.
	_check(_hits(teardown).get("kotlin_ping", 0.0) == 0.0, "S3-i", "kotlin_ping ran without being called")
	script = null
	_finish()

func _finish() -> void:
	print("PHASE1E_RESULT failures=", failures)
	get_tree().quit(1 if failures > 0 else 0)

func _check(condition: bool, case: String, detail: String) -> void:
	if not condition:
		failures += 1
		print("PHASE1E_FAIL ", case, ": ", detail)

# `probe_state` is "created=1 freed=0 ..."; pull the number out of one key.
func _counter(state: String, key: String) -> float:
	var index := state.find(key)
	if index < 0:
		return -1.0
	var rest := state.substr(index + key.length())
	return float(rest.split(" ")[0])

# `probe_state` carries "hits=_ready:2,kotlin_state:2" — the per-name dispatch histogram. The leading
# space keeps the search off "table_hits=".
func _hits(state: String) -> Dictionary:
	var index := state.find(" hits=")
	if index < 0:
		return {}
	var names := state.substr(index + 6).split(" ")[0]
	var out := {}
	if names.is_empty():
		return out
	for entry in names.split(","):
		var parts: PackedStringArray = entry.split(":")
		if parts.size() == 2:
			out[parts[0]] = float(parts[1])
	return out

# The raw token after `key`, for the non-numeric fields (`miss_names=`).
func _text(state: String, key: String) -> String:
	var index := state.find(key)
	if index < 0:
		return ""
	return state.substr(index + key.length()).split(" ")[0]

# Reads one entry out of the `miss_names=a:3,b:1` histogram the binding publishes. Unlike `table_miss`,
# a per-name count is attributable: it says whether *this* driver's call or the engine's own lookup failed.
func _miss(state: String, name: String) -> float:
	for entry in _text(state, "miss_names=").split(","):
		var parts: PackedStringArray = entry.split(":")
		if parts.size() == 2 and parts[0] == name:
			return float(parts[1])
	return 0.0
