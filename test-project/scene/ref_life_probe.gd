extends Node2D

# P5-325 — matrix 6.1 (reference responsibility: parameter / return-value lifetime) parity, run in BOTH the Kotlin
# project and the official C# reference project by parity/csharp_reference.py, which swaps
# res://scripts/ref_life_store.kt -> res://scripts/RefLifeStore.cs and compares every REF2 line.
#
# The C# baseline column said only "GC + IDisposable", which is a document inference. The measurement separates the
# two halves: IDisposable.Dispose is a DETERMINISTIC native unreference (GodotObject.base.cs:106-110 -> :135-139 ->
# runtime_interop.cpp:199-201 `if (rc->unreference()) memdelete(rc);`), and GC enters only through the finalizer
# `~GodotObject() { Dispose(false); }` (base.cs:98-101). Kotlin reaches the same deterministic return through
# release(), because it has no IDisposable at all.
#
# Liveness is read by the DRIVER, never by either twin: GDScript's is_instance_id_valid consults ObjectDB. That is
# deliberate — C#'s GodotObject.IsInstanceValid only tests `NativeInstance != IntPtr.Zero`
# (GodotObjectExtensions.cs:55-58) and Dispose zeroes NativePtr (base.cs:145), so it answers wrapper validity rather
# than object liveness, while Kotlin's isAlive answers ObjectDB. One oracle keeps the comparison honest.
#
# Cells that must hold in BOTH languages increment `failures`. Three lines are printed as DATA, not gated,
# because the languages genuinely differ (all three measured, not inferred):
#   1. REF2_BORROW / REF2_BORROW_DROP — a Kotlin `RefCounted` parameter is a borrow (count=1, and keeping the
#      wrapper does not pin the object: alive=false), while the C# wrapper handed to the same parameter already
#      owns a reference (count=2, alive=true) — bindings_generator.cpp:3899 `itype.memory_own = itype.is_ref_counted;`
#      -> :2374-2375 -> base.cs:73-76, and csharp_script.cpp:1296-1314 swaps the strong GCHandle to a weak one at
#      count 1 so "the managed instance takes responsibility of deleting the owner when GCed".
#   2. REF2_TAIL — the last loop endpoint is a SCRIPTED Resource. Kotlin's script instance holds only the Script
#      resource (KotlinScript.kt:1664-1671), never a reference on its owner, so dropping the final engine handle
#      kills it on the spot (alive=false). In C# the managed instance IS the last reference, and only the finalizer
#      `~GodotObject() { Dispose(false); }` (base.cs:98-101 -> csharp_script.cpp:1913-1947) hands it back, so the
#      endpoint outlives the frame (alive=true). This is the GC half of the baseline column, measured.
# The borrow count IS gated (a live parameter has at least one reference); that is the channel the negative control
# mutates. REF2_HOLD and REF2_RETURN both read count=2 in the two languages by DIFFERENT routes — Kotlin: engine
# handle 1 + retainFor 1; C#: engine handle 1 + the wrapper's own 1 — so they are shared cells, not differences.

const STORE_PATH := "res://scripts/ref_life_store.kt"

var failures := 0
var store = null
var store_script: Script = null

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("REF2_FAIL ", detail)

func _ready() -> void:
	print("REF2_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	store_script = load(STORE_PATH)
	_check(store_script != null, "the ref-life script resource did not load")
	if store_script == null:
		print("REF2_RESULT failures=", failures)
		preload("res://scene/probe_result.gd").finish(get_tree(), "ref_life_probe", failures)
		return
	store = Resource.new()
	store.set_script(store_script)
	_check(store.get_script() == store_script, "the scripted resource lost its script")
	_borrow()
	_hold()
	_return()
	await _cycle()
	print("REF2_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "ref_life_probe", failures)

# --- 6.1 a parameter is handed over, and the caller then walks away (count gated, liveness data) -----------------
func _borrow() -> void:
	var subject = LabelSettings.new()
	var sid := subject.get_instance_id()
	var answer := str(store.call("kotlin_borrow", subject))
	var reported := -1
	if answer.begins_with("count="):
		reported = int(answer.substr(6))
	_check(reported >= 1, "a live parameter was reported at %s references: %s" % [str(reported), answer])
	print("REF2_BORROW ", answer)
	subject = null
	var alive := is_instance_id_valid(sid)
	print("REF2_BORROW_DROP alive=", alive)

# --- 6.1 an explicit hold outlives the caller, and the disposal entry point returns it on the spot (shared) ------
func _hold() -> void:
	var subject = LabelSettings.new()
	var sid := subject.get_instance_id()
	var answer := str(store.call("kotlin_hold", subject))
	print("REF2_HOLD ", answer)
	subject = null
	var alive := is_instance_id_valid(sid)
	_check(alive, "an explicit hold did not outlive the caller's handle")
	print("REF2_HOLD_DROP alive=", alive)
	var cleared := str(store.call("kotlin_dispose"))
	_check(cleared == "cleared=true", "kotlin_dispose answered %s want=cleared=true" % cleared)
	var after := is_instance_id_valid(sid)
	_check(not after, "the disposal entry point did not return the last reference deterministically")
	print("REF2_DISPOSE alive=", after)

# --- 6.1 a returned object: the store keeps its own hold, so the caller's handle is not the last one (shared) ----
func _return() -> void:
	var made = store.call("kotlin_make")
	_check(made != null, "kotlin_make returned null")
	if made == null:
		return
	var mid = made.get_instance_id()
	var answer := str(store.call("kotlin_count", made))
	print("REF2_RETURN ", answer)
	made = null
	var alive := is_instance_id_valid(mid)
	_check(alive, "the store's own hold did not survive the caller dropping the returned handle")
	print("REF2_RETURN_DROP alive=", alive)
	store.call("kotlin_dispose")
	var after := is_instance_id_valid(mid)
	_check(not after, "disposing the store's hold left the returned object alive")
	print("REF2_RETURN_DISPOSE alive=", after)

# --- 6.1 a closed loop holds itself; breaking one edge from the reachable side takes the peer down (shared) ------
# The tail after the last handle drops is DATA: see the header, item 2.
func _cycle() -> void:
	var left = Resource.new()
	left.set_script(store_script)
	var right = Resource.new()
	right.set_script(store_script)
	var lid := left.get_instance_id()
	var rid := right.get_instance_id()
	_check(int(left.call("kotlin_link", right)) == 1, "the first edge was not registered")
	_check(int(right.call("kotlin_link", left)) == 1, "the second edge was not registered")
	right = null
	var both := is_instance_id_valid(lid) and is_instance_id_valid(rid)
	_check(both, "the closed loop did not hold both endpoints on its own")
	print("REF2_CYCLE alive=", both)
	var broken := str(left.call("kotlin_unlink"))
	_check(broken == "edges_released=1", "kotlin_unlink answered %s want=edges_released=1" % broken)
	var peer := is_instance_id_valid(rid)
	var mine := is_instance_id_valid(lid)
	_check(not peer and mine,
		"breaking one edge answered peer=%s self=%s want=false/true" % [str(peer), str(mine)])
	print("REF2_CYCLE_BREAK peer_alive=", peer, " self_alive=", mine)
	left = null
	await get_tree().process_frame
	print("REF2_TAIL alive=", is_instance_id_valid(lid))