extends Node

# M2 spike 5 — the review fixes: script-instance ownership, real CallError reporting, and the
# loader's construction reference.
#
# P1 (评审 P1): 4.8's `Object` keeps only `ScriptInstance *` (core/object/object.h:451); `set_script`'s
# `Ref<Script>` is a local that dies with the call (object.cpp:1050-1085) and `get_script()` rebuilds a
# temporary from the raw pointer (object.cpp:1089-1090). Before this batch our instance stored that raw
# pointer only, so an attached script could outlive the resource it points at. Now every live instance
# holds exactly one `RefCounted` reference and gives it back in `siFree`. `Object::_predelete()` runs
# `memdelete(script_instance)` (object.cpp:150), so both paths that end an instance — node deletion and
# `set_script(null)` (object.cpp:1061) — go through that release.
#
# P2 (评审 P2): `CallError::expected` is a Variant type for INVALID_ARGUMENT and an argument count for the
# arity errors (core/variant/callable.h:56-69). -1 there made `Variant::get_type_name` fall through to
# `return ""` (core/variant/variant.cpp:195-199), so GDScript printed "from String to ." instead of naming
# the type (modules/gdscript/gdscript_vm.cpp:144). The driver fires all four error kinds and checks that a
# failed call leaves the instance state untouched.
#
# Third: `_load` used to leave one reference per load behind (phase1g: created=5 freed=3 plus
# "1 resources still in use at exit"). Its construction reference now sits on the deferred stack and is
# dropped at the next language `_frame`, which is why this driver awaits frames in H-d.

const KT_PATH := "res://scripts/player.kt"

var failures := 0
var loader = null
var loader_registered := false

func _ready() -> void:
	print("PHASE1H_BEGIN godot=", Engine.get_version_info().get("string", "?"))

	# ---- H-a: one reference per attached instance ------------------------------------------
	# Named `attached_script`, not `script`: `script` is the property `Object::_bind_methods` installs on
	# every object, and GDScript refuses a local that shadows an attribute of the base class.
	var attached_script = KotlinScript.new()
	_check(attached_script != null and is_instance_valid(attached_script), "H-a", "KotlinScript.new() produced nothing")
	if attached_script == null:
		_finish()
		return
	_check(attached_script.kotlin_bind_class("Player"), "H-a", "kotlin_bind_class(Player) refused")
	var ref_base = int(attached_script.get_reference_count())
	var probe_a = _script_probe()

	var a = Node2D.new()
	a.set_script(attached_script)
	add_child(a)
	var b = Node2D.new()
	b.set_script(attached_script)
	add_child(b)

	var ref_attached = int(attached_script.get_reference_count())
	var probe_b = _script_probe()
	print("PHASE1H_REF base=", ref_base, " attached=", ref_attached)
	print("PHASE1H_PROBE_ATTACH_A=", probe_a)
	print("PHASE1H_PROBE_ATTACH_B=", probe_b)
	_check(ref_attached - ref_base == 2, "H-a",
		"two attachments changed the script refcount by %d, not 2" % (ref_attached - ref_base))
	_check(_delta(probe_a, probe_b, "script_refs_held=") == 2.0, "H-a", "the instances did not register 2 held refs")
	_check(_delta(probe_a, probe_b, "ref_take=") == 2.0, "H-a", "RefCounted.reference() did not run twice")
	_check(_delta(probe_a, probe_b, "ref_take_fail=") == 0.0, "H-a", "a reference call was refused")
	_check(_delta(probe_a, probe_b, "ref_destroy=") == 0.0, "H-a", "attaching destroyed something")
	_check(a.call("kotlin_ping") == "pong", "H-a", "the first instance does not dispatch")
	_check(b.call("kotlin_ping") == "pong", "H-a", "the second instance does not dispatch")
	_check(a.call("kotlin_state") != b.call("kotlin_state"), "H-a", "the two instances share state")

	# ---- H-b: the four real error branches --------------------------------------------------
	var id_a = a.get_instance_id()
	var state_before: String = a.call("kotlin_state")
	print("PHASE1H_STATE_BEFORE=", state_before)
	var probe_c = probe_a

	# wrong argument type — this is the case whose diagnostic used to lose the expected type
	var bad_type = _call1(a, "kotlin_bump", "abc")
	var probe_d = _script_probe()
	print("PHASE1H_BAD_TYPE=", str(bad_type), " ERR_ARGS=", _value(probe_d, "err_invalid_argument="))
	_check(bad_type == null, "H-b", "a mistyped call returned %s instead of nothing" % str(bad_type))
	_check(_delta(probe_c, probe_d, "err_invalid_argument=") == 1.0, "H-b", "the type error was not counted")
	_check(_delta(probe_c, probe_d, "err_too_few=") == 0.0, "H-b", "a type error was reported as an arity error")

	# too few arguments
	var probe_e = probe_d
	var too_few = _call0(a, "kotlin_bump")
	var probe_f = _script_probe()
	print("PHASE1H_TOO_FEW=", str(too_few))
	_check(too_few == null, "H-b", "a short call returned %s" % str(too_few))
	_check(_delta(probe_e, probe_f, "err_too_few=") == 1.0, "H-b", "too-few-arguments was not counted")

	# too many arguments
	var probe_g = probe_f
	var too_many = _call1(a, "kotlin_ping", 7)
	var probe_h = _script_probe()
	print("PHASE1H_TOO_MANY=", str(too_many))
	_check(too_many == null, "H-b", "an over-long call returned %s" % str(too_many))
	_check(_delta(probe_g, probe_h, "err_too_many=") == 1.0, "H-b", "too-many-arguments was not counted")

	# nonexistent method — the table's negative answer, not a name the script declares.
	# `err_invalid_method` is asserted through the per-name histogram: `Object::callp` forwards every name
	# the caller could not resolve through ClassDB to the script instance, so the aggregate also counts
	# calls the engine makes on its own. Only this driver's own name has to move by exactly one.
	var probe_i = probe_h
	var unknown = _call0(a, "kotlin_no_such_method")
	var probe_j = _script_probe()
	print("PHASE1H_UNKNOWN=", str(unknown))
	print("PHASE1H_MISSES=", _text(probe_j, "miss_names="))
	_check(unknown == null, "H-b", "a nonexistent method returned %s" % str(unknown))
	_check(_miss(probe_j, "kotlin_no_such_method") - _miss(probe_i, "kotlin_no_such_method") == 1.0, "H-b",
		"the driver's own negative call was not counted exactly once")

	# every one of them has to be visible in the aggregate too
	_check(_delta(probe_c, probe_j, "dispatch_error=") ==
		_delta(probe_c, probe_j, "err_invalid_argument=") + _delta(probe_c, probe_j, "err_too_few=") +
		_delta(probe_c, probe_j, "err_too_many=") + _delta(probe_c, probe_j, "err_invalid_method="),
		"H-b", "dispatch_error is not the sum of the kinds it claims to cover")

	# and none of them may have touched this instance's state
	var state_after: String = a.call("kotlin_state")
	print("PHASE1H_STATE_AFTER=", state_after)
	_check(state_after == state_before, "H-b", "a failed call changed the instance state: %s -> %s" % [state_before, state_after])
	_check(KotlinScript.new().instance_state(id_a) == state_before, "H-b", "the registry state moved as well")

	# a good call still works after all that noise
	_check(a.call("kotlin_bump", 5) == "bumps=5", "H-b", "the dispatcher broke after reporting errors")
	var state_bumped: String = a.call("kotlin_state")
	print("PHASE1H_STATE_BUMPED=", state_bumped)
	_check(state_bumped.contains("bumps=5"), "H-b", "the counter moved but the snapshot does not show it: %s" % state_bumped)

	# ---- H-c: drop every outside reference --------------------------------------------------
	# The engine gives nothing back for holding a script (object.h:451 stores only the instance), so from
	# here the only references on `attached_script` are the two the instances took in H-a.
	var ids = "%d,%d" % [a.get_instance_id(), b.get_instance_id()]
	attached_script = null
	print("PHASE1H_AFTER_NULL ids=", ids)
	_check(a.get_script() != null, "H-c", "the script resource died with the outside reference")
	_check(b.get_script() != null, "H-c", "the second node lost its script too")
	_check(a.get_script().get_class() == "KotlinScript", "H-c", "get_script() answers a different class")
	_check(a.call("kotlin_ping") == "pong", "H-c", "the first node stopped working once the script variable went")
	_check(b.call("kotlin_ping") == "pong", "H-c", "the second node stopped working")
	# the same per-instance object, with the bumps the good call earned: the resource stayed alive *and*
	# this node kept its own state rather than rebuilding one
	_check(a.call("kotlin_state") == state_bumped, "H-c",
		"state was lost with the outside reference: %s -> %s" % [state_bumped, a.call("kotlin_state")])
	_check(state_bumped.contains("script=Player"), "H-c",
		"the snapshot is not a Player instance's own state: %s" % state_bumped)
	_check(int(a.get_script().get_reference_count()) >= 2, "H-c", "the held references are not on the object")
	print("PHASE1H_PROBE_OUTSIDE_REF_DROPPED=", _script_probe())

	# ---- H-d: the loader's construction reference is given back at the next frame -----------
	loader = KotlinFormatLoader.new()
	_check(loader != null, "H-d", "KotlinFormatLoader.new() produced nothing")
	if loader != null:
		ResourceLoader.add_resource_format_loader(loader)
		loader_registered = true
		var loaded = ResourceLoader.load(KT_PATH)
		var during: String = loader.probe_state()
		print("PHASE1H_LOADER_DURING=", during)
		_check(loaded != null and loaded.get_class() == "KotlinScript", "H-d", "the .kt load produced no script")
		_check(_value(during, "load_defer=") == 1.0, "H-d", "_load did not queue its construction reference: %s" % during)
		_check(_value(during, "pending_release=") == 1.0, "H-d", "the deferred reference is not on the stack: %s" % during)
		if loaded != null:
			var holder = Node2D.new()
			holder.set_script(loaded)
			add_child(holder)
			_check(holder.call("kotlin_ping") == "pong", "H-d", "the disk script does not dispatch")
			# two frames: `_frame` is where the drain runs
			await get_tree().process_frame
			await get_tree().process_frame
			var drained: String = loader.probe_state()
			print("PHASE1H_LOADER_AFTER_FRAME=", drained)
			_check(_value(drained, "pending_release=") == 0.0, "H-d", "the construction reference never came back: %s" % drained)
			_check(_value(drained, "ref_release=") >= 1.0, "H-d", "no release was performed at all")
			# dropping our reference must not pull the cached resource down with it
			_check(ResourceLoader.has_cached(KT_PATH), "H-d", "the cache lost the script after the drain")
			_check(holder.call("kotlin_ping") == "pong", "H-d", "the drained script stopped working")
			_check(loaded.get_reference_count() >= 1, "H-d", "the drained resource has no reference left")
			print("PHASE1H_REF_AFTER_DRAIN=", loaded.get_reference_count())
			print("PHASE1H_PROBE_AFTER_DRAIN=", _script_probe())
			loaded = null
			remove_child(holder)
			holder.free()

	# ---- H-e: set_script(null) releases exactly the instance's reference ---------------------
	# Two references are held here: the other node's, and none from outside (H-c took that variable away).
	var probe_k = _script_probe()
	b.set_script(null)
	var probe_l = _script_probe()
	print("PHASE1H_DETACHED=", probe_l)
	_check(_value(probe_k, "script_refs_held=") == 2.0, "H-e", "the baseline is not two held references: %s" % probe_k)
	_check(_delta(probe_k, probe_l, "ref_release=") == 1.0, "H-e", "detaching did not release one reference")
	_check(_value(probe_l, "script_refs_held=") == 1.0, "H-e", "the held counter did not come down to one: %s" % probe_l)
	_check(_delta(probe_k, probe_l, "ref_destroy=") == 0.0, "H-e", "detaching one node destroyed the script")
	_check(b.get_script() == null, "H-e", "set_script(null) left an instance behind")
	_check(a.call("kotlin_ping") == "pong", "H-e", "the surviving node broke when the other one detached")

	# ---- H-f: the last instance destroyed releases the resource ------------------------------
	remove_child(b)
	b.free()
	remove_child(a)
	a.free()
	var probe_m = _script_probe()
	print("PHASE1H_AFTER_FREE=", probe_m)
	_check(_delta(probe_k, probe_m, "script_refs_destroyed=") == 1.0, "H-f",
		"the last instance did not destroy the script: %s" % probe_m)
	_check(_value(probe_m, "script_refs_held=") == 0.0, "H-f", "an instance still claims a reference: %s" % probe_m)
	_check(_value(probe_m, "instances_alive=") == 0.0, "H-f", "the registry still lists instances: %s" % probe_m)
	_check(_value(probe_m, "base_script_gone=") == 0.0, "H-f",
		"the registration-time probe object was destroyed by refcounting, not by unregister")
	_check(_value(probe_m, "ref_take_fail=") == 0.0, "H-f", "a reference call was refused during the run")
	_check(_value(probe_m, "ref_bind_fail=") == 0.0, "H-f", "the RefCounted method binds could not be resolved")

	_finish()

# --- helpers ----------------------------------------------------------------------------

# Each erroring call runs in its own function: GDScript unwinds out of the *calling* function when a call
# reports a CallError, so this keeps one bad call from skipping the rest of the test.

func _call0(node, method: String) -> Variant:
	return node.call(method)

func _call1(node, method: String, argument) -> Variant:
	return node.call(method, argument)

func _script_probe() -> String:
	# The class-level counters, read through a throwaway instance. The instance is RefCounted, so it goes
	# when this local does — that is the accounting GDScript uses, and it is why `created` and `freed` move
	# together here without any script being attached.
	var probe = KotlinScript.new()
	return str(probe.probe_state())

func _value(state: String, key: String) -> float:
	var index := state.find(key)
	if index < 0:
		return -1.0
	return float(state.substr(index + key.length()).split(" ")[0])

func _delta(before: String, after: String, key: String) -> float:
	return _value(after, key) - _value(before, key)

# The raw token after `key`, for the non-numeric fields (`hits=`, `miss_names=`).
func _text(state: String, key: String) -> String:
	var index := state.find(key)
	if index < 0:
		return ""
	return state.substr(index + key.length()).split(" ")[0]

# Reads one entry out of the `miss_names=a:3,b:1` histogram the binding publishes.
func _miss(state: String, name: String) -> float:
	for entry in _text(state, "miss_names=").split(","):
		var parts := entry.split(":")
		if parts.size() == 2 and parts[0] == name:
			return float(parts[1])
	return 0.0

func _finish() -> void:
	if loader != null and loader_registered:
		ResourceLoader.remove_resource_format_loader(loader)
		loader_registered = false
	print("PHASE1H_LOADER_FINAL=", str(loader))
	print("PHASE1H_RESULT failures=", failures)
	if failures == 0:
		print("PHASE1H_OK")
	get_tree().quit(1 if failures > 0 else 0)

func _check(condition: bool, case: String, detail: String) -> void:
	if not condition:
		failures += 1
		print("PHASE1H_FAIL ", case, ": ", detail)
