extends Node2D

# P5-324 — matrix 6.2 (script swap / reclaim) parity, run in BOTH the Kotlin project and the official C# reference
# project by parity/csharp_reference.py, which swaps res://scripts/swap_store_a.kt -> res://scripts/SwapStoreA.cs and
# swap_store_b.kt -> SwapStoreB.cs, then compares every SWAP line. The channel is the engine's own script mount:
# Object.set_script, Object.get / has_method / get_script, and the `(object, name)` Callable the attribute form
# hands out. Nothing here reads a language-private ledger.
#
# The claim under test is the matrix's own wording for 6.2: an existing `(object, name)` handle resolves BY NAME to
# the new script after a swap, the old incarnation's credentials stop answering, and reclaim follows script
# identity. The C# baseline column said only "GC 处理", which is a document inference, not a measurement.
#
# The swap is engine code in both languages: Object::set_script memdeletes the incumbent ScriptInstance
# synchronously and only then calls instance_create, and it never re-sends NOTIFICATION_READY. Two consequences are
# measured here rather than assumed: `_ready` runs on tree entry only (so a swapped-in instance reads its declared
# default, not its lifecycle value), and a remount after `set_script(null)` builds another fresh instance.
#
# Every observable used here is silent on refusal, which is what keeps this driver at zero engine ERROR lines in
# both variants: Object::_get_bind / _set_bind call get/set without an r_valid out-param (core/object/object.cpp:1756-1762),
# Callable::is_valid for a name-keyed callable is `get_object() && get_object()->has_method(get_method())`
# (core/variant/callable.cpp), and no call is made through a handle whose method has gone away.
#
# This cell measured ZERO language differences: all eleven lines are byte-identical, including the ownership count.
# The matrix's C# column said "GC 处理", and the measurement corrects that inference — the native Script reference is
# deterministic, not GC'd. In 4.8 the Object keeps no counted Ref<Script> of its own (core/object/object.h:451 is
# only `ScriptInstance *script_instance`, and Object::get_script answers `script_instance->get_script()`,
# core/object/object.cpp:1089-1091), so the ONE counted reference lives in the instance: C#'s CSharpInstance::script
# (modules/mono/csharp_script.h:374, taken at csharp_script.cpp:2587) and Kotlin's ScriptInstanceData
# (KotlinScript.kt:1664-1671). SWAP_REFS therefore asserts a mount delta of 1 in both languages, and SWAP_RELEASE
# asserts the synchronous return to baseline when the instance is swapped out or removed.
#
# Out of scope this round: the exception boundary (matrix 6.4) stays with fault_probe, whose Kotlin-ledger criteria
# C# cannot spell and whose deliberate diagnostics need a measured release count; cross-script typed borrows are
# cross_script_probe's cell (2.11); signal/closure ownership is signal_meta's (6.3).

class TwinA:
	extends Node2D
	var power := 10
	var label := "alpha"

	func _ready() -> void:
		power = 15

	func hello() -> String:
		return "twin-a"

class TwinB:
	extends Node2D
	var power := 20
	var label := "beta"

	func _ready() -> void:
		power = 25

	func hello() -> String:
		return "twin-b"

var failures := 0
var node = null
var script_a: Script = null
var script_b: Script = null
var handle: Variant = null

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("SWAP_FAIL ", detail)

func _ready() -> void:
	print("SWAP_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	script_a = load("res://scripts/swap_store_a.kt")
	script_b = load("res://scripts/swap_store_b.kt")
	_check(script_a != null and script_b != null, "a swap script resource did not load")
	if script_a == null or script_b == null:
		print("SWAP_RESULT failures=", failures)
		preload("res://scene/probe_result.gd").finish(get_tree(), "swap_probe", failures)
		return
	node = Node2D.new()
	node.name = "Swapped"
	_mount()
	_handle()
	_state()
	_refs()
	_null()
	_remount()
	_twin()
	_plain()
	print("SWAP_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "swap_probe", failures)

# --- 6.2 the first incarnation runs its own lifecycle override once, on tree entry (shared) ----------------------
func _mount() -> void:
	node.set_script(script_a)
	add_child(node)
	var hello := str(node.call("kotlin_hello"))
	var label := str(node.get("label"))
	var power := int(node.get("power"))
	var has: bool = node.has_method("kotlin_hello")
	_check(hello == "hello-a", "the mounted script answered '%s' want='hello-a'" % hello)
	_check(label == "alpha" and power == 15,
		"the mounted instance read label=%s power=%d want=alpha/15" % [label, power])
	_check(has, "the mounted node does not advertise its own method")
	print("SWAP_MOUNT hello=", hello, " label=", label, " power=", power, " has=", has)

# --- 6.2 the handle is an `(object, name)` pair, so it re-resolves against the incumbent instance (shared) --------
func _handle() -> void:
	handle = node.kotlin_hello
	var before := str(handle.call())
	node.set_script(script_b)
	var after := str(handle.call())
	var fresh_handle: Variant = node.kotlin_hello
	var fresh := str(fresh_handle.call())
	var method := str(fresh_handle.get_method())
	var valid: bool = handle.is_valid()
	_check(before == "hello-a", "the pre-swap handle answered '%s' want='hello-a'" % before)
	# One assertion for the whole re-resolution claim: the negative control mutates SwapStoreB.kotlin_hello and must
	# fail exactly here, not in two places that describe one behaviour.
	_check(after == "hello-b" and fresh == "hello-b",
		"a handle formed before the swap did not resolve to the new script: after=%s fresh=%s want=hello-b" %
		[after, fresh])
	_check(method == "kotlin_hello", "the swapped handle names '%s' want='kotlin_hello'" % method)
	_check(valid, "the handle stopped being valid while the new script still declares the method")
	print("SWAP_HANDLE before=", before, " after=", after, " fresh=", fresh, " method=", method, " valid=", valid)

# --- 6.2 the swapped-in instance is fresh, and the engine did not re-run its lifecycle override (shared) ----------
func _state() -> void:
	var state := str(node.call("kotlin_state"))
	var power := int(node.get("power"))
	var ready := power == 25
	_check(state == "script=SwapStoreB label=beta power=20 hits=2",
		"the swapped-in instance answered '%s' want='script=SwapStoreB label=beta power=20 hits=2'" % state)
	_check(not ready, "set_script re-ran the lifecycle override on an already-tree'd node: power=%d" % power)
	print("SWAP_STATE state=", state, " ready=", ready)

# --- 6.2 ownership: one counted Script reference per mounted instance, returned synchronously (shared) -------------
func _refs() -> void:
	# The counts are read as deltas against a baseline taken while no node carried the script, so the resource
	# cache and this driver's own locals cancel out and only the mount's contribution remains. That contribution is
	# exactly one in both languages: the Object holds no Ref<Script> of its own, the instance holds the only one.
	var a0 := script_a.get_reference_count()
	var b0 := script_b.get_reference_count()
	var probe := Node2D.new()
	probe.set_script(script_a)
	var a_mounted := script_a.get_reference_count() - a0
	probe.set_script(script_b)
	var a_swapped := script_a.get_reference_count() - a0
	var b_mounted := script_b.get_reference_count() - b0
	probe.set_script(null)
	var b_null := script_b.get_reference_count() - b0
	probe.set_script(script_a)
	var a_remount := script_a.get_reference_count() - a0
	probe.free()
	_check(a_mounted == 1 and b_mounted == 1 and a_remount == 1,
		"a mounted instance did not hold exactly one counted Script reference: a=%d b=%d remount=%d want=1/1/1" %
		[a_mounted, b_mounted, a_remount])
	_check(a_swapped == 0 and b_null == 0,
		"a swapped-out or removed script kept a reference: a_swapped=%d b_null=%d want=0/0" % [a_swapped, b_null])
	print("SWAP_REFS a_mounted=", a_mounted, " b_mounted=", b_mounted, " a_remount=", a_remount)
	print("SWAP_RELEASE a_swapped=", a_swapped, " b_null=", b_null)

# --- 6.2 removing the script leaves the node alive and answering nothing (shared) --------------------------------
func _null() -> void:
	node.set_script(null)
	var has: bool = node.has_method("kotlin_hello")
	var script = node.get_script()
	var label = node.get("label")
	var attribute = node.get("kotlin_hello")
	var valid: bool = handle.is_valid()
	_check(is_instance_valid(node), "the node did not survive having its script removed")
	_check(not has and script == null,
		"a scriptless node still answers has_method=%s script=%s" % [str(has), str(script)])
	_check(label == null and attribute == null,
		"a scriptless node answered label=%s attribute=%s want=<null>/<null>" % [str(label), str(attribute)])
	_check(not valid, "a handle whose method no longer exists still reports itself valid")
	print("SWAP_NULL has=", has, " script=", script, " label=", label, " attribute=", attribute, " valid=", valid)

# --- 6.2 a remount builds another fresh instance; it does not restore the old one (shared) -----------------------
func _remount() -> void:
	node.set_script(script_a)
	var hello := str(node.call("kotlin_hello"))
	var label := str(node.get("label"))
	var power := int(node.get("power"))
	var ready := power == 15
	_check(hello == "hello-a" and label == "alpha",
		"the remounted script answered hello=%s label=%s want=hello-a/alpha" % [hello, label])
	_check(power == 10 and not ready,
		"a remount restored the old incarnation or re-ran _ready: power=%d want=10" % power)
	print("SWAP_REMOUNT hello=", hello, " label=", label, " power=", power, " ready=", ready)

# --- the engine-level anchor: GDScript's own set_script answers the same contract (shared) -----------------------
func _twin() -> void:
	var twin := TwinA.new()
	twin.name = "Twin"
	add_child(twin)
	var twin_handle: Variant = twin.hello
	var before := str(twin_handle.call())
	twin.set_script(TwinB)
	var after := str(twin_handle.call())
	var fresh_handle: Variant = twin.hello
	var fresh := str(fresh_handle.call())
	twin.set_script(null)
	var null_has: bool = twin.has_method("hello")
	var null_valid: bool = twin_handle.is_valid()
	twin.set_script(TwinA)
	var remount := str(twin.call("hello"))
	var power := int(twin.get("power"))
	_check(before == "twin-a" and after == "twin-b" and fresh == "twin-b",
		"the GDScript twin's handle answered %s/%s/%s want=twin-a/twin-b/twin-b" % [before, after, fresh])
	_check(not null_has and not null_valid,
		"the GDScript twin kept answering after set_script(null): has=%s valid=%s" %
		[str(null_has), str(null_valid)])
	_check(remount == "twin-a" and power == 10,
		"the GDScript twin's remount answered %s power=%d want=twin-a/10" % [remount, power])
	print("SWAP_TWIN before=", before, " after=", after, " fresh=", fresh, " null_has=", null_has,
		" null_valid=", null_valid, " remount=", remount, " power=", power)

# --- the fixed-arity method the negative control leaves alone (shared) -------------------------------------------
func _plain() -> void:
	var plain := Callable(node, "kotlin_plain")
	var answer = plain.call(3)
	_check(plain.get_argument_count() == 1, "kotlin_plain answers arity %s want=1" % str(plain.get_argument_count()))
	_check(int(answer) == 6, "kotlin_plain(3)=%s want=6" % str(answer))
	print("SWAP_PLAIN args=", plain.get_argument_count(), " call=", answer)