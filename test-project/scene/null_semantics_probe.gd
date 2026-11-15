extends Node2D

# P5-326 — matrix 2.8 (nullability and null semantics) parity, run in BOTH the Kotlin project and the official C#
# reference project by parity/csharp_reference.py, which swaps
# res://scripts/null_semantics_store.kt -> res://scripts/NullSemanticsStore.cs and compares every NULL line.
#
# The C# baseline column said only "引用类型可 null", a document inference. The measurement pins three channels:
#   * a reference-type parameter receives NIL as null — VariantUtils.ConvertToGodotObjectPtr answers IntPtr.Zero
#     for a non-OBJECT Variant or ObjectId 0 (GodotSharp Core/NativeInterop/VariantUtils.cs:495-501), and
#     ConvertToGodotObject turns that into null (:504-505). Silent, no class check.
#   * a `string` parameter receives NIL as the EMPTY STRING — ConvertToString's Nil case returns "" (:507-512).
#   * `= null` never reaches the engine: the generator always emits `defaultArguments: null`
#     (Godot.SourceGenerators/ScriptMethodsGenerator.cs:355-356).
#
# Cells that must hold in BOTH languages increment `failures`. Three lines are printed as DATA, not gated,
# because the languages genuinely differ:
#   1. NULL_STRING — Kotlin `String?` receives null, C# `string` receives "" (VariantUtils.cs:507-512).
#   2. NULL_DEFAULT_META — Kotlin publishes one NIL default, C# publishes none (ScriptMethodsGenerator.cs:355-356).
#   3. NULL_NONNULL — Kotlin's NON-NULL `Node` spelling refuses NIL with INVALID_ARGUMENT (the call answers NIL and
#      the engine prints one refusal line, whitelisted in dev.py); C#'s reference type has no non-null promise at
#      the boundary and the body answers normally. This is Kotlin's own stricter contract, not a gap.
# The GDScript twin in this file is the third witness: it accepts null on both spellings, so its line is shared.

const STORE_PATH := "res://scripts/null_semantics_store.kt"

var failures := 0
var store = null
var store_script: Script = null

class TwinNull extends RefCounted:
	func kotlin_maybe_node(target: Node) -> String:
		return "null" if target == null else "node"

	func kotlin_take_node(target: Node) -> String:
		return "node"

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("NULL_FAIL ", detail)

func _method(list: Array, method_name: String) -> Variant:
	for entry in list:
		if str(entry["name"]) == method_name:
			return entry
	return null

func _ready() -> void:
	print("NULL_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	store_script = load(STORE_PATH)
	_check(store_script != null, "the null-semantics script resource did not load")
	if store_script == null:
		print("NULL_RESULT failures=", failures)
		preload("res://scene/probe_result.gd").finish(get_tree(), "null_semantics_probe", failures)
		return
	store = Resource.new()
	store.set_script(store_script)
	_check(store.get_script() == store_script, "the scripted resource lost its script")
	_nullable()
	_echo()
	_string()
	_default_meta()
	_nonnull()
	_metadata()
	_twin()
	print("NULL_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "null_semantics_probe", failures)

# --- 2.8 a nullable object parameter receives NIL as null, and a live object as itself (shared) -----------------
func _nullable() -> void:
	var node_answer := str(store.call("kotlin_maybe_node", null))
	var ref_answer := str(store.call("kotlin_maybe_ref", null))
	var object_answer := str(store.call("kotlin_maybe_object", null))
	_check(node_answer == "null", "a nullable Node parameter did not receive null: %s" % node_answer)
	_check(ref_answer == "null", "a nullable RefCounted parameter did not receive null: %s" % ref_answer)
	_check(object_answer == "null", "a nullable GodotObject parameter did not receive null: %s" % object_answer)
	print("NULL_MAYBE node=", node_answer, " ref=", ref_answer, " object=", object_answer)
	var subject = LabelSettings.new()
	var live_node := str(store.call("kotlin_maybe_node", self))
	var live_ref := str(store.call("kotlin_maybe_ref", subject))
	var live_object := str(store.call("kotlin_maybe_object", self))
	_check(live_node == "node", "a live Node reached a nullable parameter as %s" % live_node)
	_check(live_ref == "ref", "a live RefCounted reached a nullable parameter as %s" % live_ref)
	_check(live_object == "object", "a live GodotObject reached a nullable parameter as %s" % live_object)
	print("NULL_LIVE node=", live_node, " ref=", live_ref, " object=", live_object)

# --- 2.8 a nullable return crosses null as NIL and a live object as the same object (shared) --------------------
func _echo() -> void:
	var nil_answer = store.call("kotlin_echo_node", null)
	var same_answer = store.call("kotlin_echo_node", self)
	_check(nil_answer == null, "a null return did not cross as NIL: %s" % str(nil_answer))
	_check(same_answer == self, "a live return did not cross as the same object: %s" % str(same_answer))
	print("NULL_ECHO nil=", nil_answer == null, " same=", same_answer == self)

# --- 2.8 a nullable scalar parameter: accepted in both, but the value differs (gate shared, value data) ---------
func _string() -> void:
	var answer := str(store.call("kotlin_maybe_string", null))
	_check(answer != "<null>", "a nullable String parameter was refused: %s" % answer)
	print("NULL_STRING answer=", answer)

# --- 2.8 the `= null` default as the engine sees it (data) ------------------------------------------------------
func _default_meta() -> void:
	var list: Array = store_script.get_script_method_list()
	var entry = _method(list, "kotlin_maybe_default")
	var size := -1
	if entry != null:
		size = int(entry["default_args"].size())
	print("NULL_DEFAULT_META size=", size)

# --- 2.8 the NON-NULL spelling handed NIL: Kotlin refuses, C# accepts (data) ------------------------------------
# The refusal aborts the GDScript function that made the call (the VM's error path leaves the current frame, the
# same trap P0-7 found in debugger_probe), so the call sits in its own wrapper: the wrapper answers NIL and this
# function still prints. refcount_probe R-g uses the identical shape for the identical reason.
func _call1(method: String, argument) -> Variant:
	return store.call(method, argument)

func _nonnull() -> void:
	var answer = _call1("kotlin_take_node", null)
	print("NULL_NONNULL answer=", str(answer))

# --- 2.8 metadata is the same OBJECT shape for both spellings (shared) ------------------------------------------
func _metadata() -> void:
	var list: Array = store_script.get_script_method_list()
	var maybe = _method(list, "kotlin_maybe_node")
	var echo = _method(list, "kotlin_echo_node")
	var take = _method(list, "kotlin_take_node")
	var maybe_type := -1
	var echo_type := -1
	var take_type := -1
	if maybe != null and int(maybe["args"].size()) == 1:
		maybe_type = int(maybe["args"][0]["type"])
	if echo != null:
		echo_type = int(echo["return"]["type"])
	if take != null and int(take["args"].size()) == 1:
		take_type = int(take["args"][0]["type"])
	_check(maybe_type == TYPE_OBJECT, "the nullable parameter published type %d want=24" % maybe_type)
	_check(echo_type == TYPE_OBJECT, "the nullable return published type %d want=24" % echo_type)
	_check(take_type == TYPE_OBJECT, "the non-null parameter published type %d want=24" % take_type)
	print("NULL_META maybe_arg=", maybe_type, " echo_ret=", echo_type, " take_arg=", take_type)

# --- 2.8 the GDScript witness: both spellings accept null (shared, same file in both projects) ------------------
func _twin() -> void:
	var twin = TwinNull.new()
	var maybe := str(twin.kotlin_maybe_node(null))
	var take := str(twin.kotlin_take_node(null))
	_check(maybe == "null", "the GDScript twin did not receive null: %s" % maybe)
	_check(take == "node", "the GDScript twin refused null on a typed Node parameter: %s" % take)
	print("NULL_TWIN maybe=", maybe, " take=", take)