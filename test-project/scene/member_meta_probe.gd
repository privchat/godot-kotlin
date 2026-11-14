extends Node2D

# P5-317 — matrix 2.14 (`obj.method_name` property-form handle) parity, run in BOTH the Kotlin project and the
# official C# reference project by parity/csharp_reference.py, which swaps
# res://scripts/member_meta_store.kt -> res://scripts/MemberMetaStore.cs and compares every MEMBER_META line. The
# channel is the engine's real named-property path: in GDScript `holder.kotlin_hello` is one GET_NAMED opcode that
# asks the script instance. C# answers it in CSharpInstance::get (csharp_script.cpp:1522-1582) property trampoline ->
# Signal(id,name) -> Callable(id,name) -> _get; Kotlin answers it in siGet with the same signal-before-method order.
# A GDScript twin method/signal/property is declared in this same file so the engine's own native handle access
# anchors the comparison. Nothing here reads a language-private ledger.
#
# Cells that must hold in BOTH languages increment `failures`: a method name read as an attribute yields a real
# CALLABLE that is_valid(), answers get_argument_count() from the published method list (0 and 2) and calls through;
# a signal name read as an attribute yields a real SIGNAL whose get_name() is the signal; a declared @Export property
# still reads its String value. The handle type, validity, arity and call result are the shared contract; the twin
# anchors what the engine's native language answers for the same attribute spellings.

signal twin_pinged(amount: int)

var failures := 0
var holder = null
var store_res = null
var twin_label: String = "membermeta"

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("MEMBER_META_FAIL ", detail)

func twin_hello() -> String:
	return "hello"

func twin_add(left: int, right: int) -> int:
	return left + right

func _ready() -> void:
	print("MEMBER_META_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	store_res = load("res://scripts/member_meta_store.kt")
	holder = Node2D.new()
	holder.name = "Holder"
	holder.set_script(store_res)
	add_child(holder)
	_method_handle()
	_signal_handle()
	_property_handle()
	_twin_handles()
	print("MEMBER_META_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "member_meta_probe", failures)

# --- 2.14 a method name read as an attribute yields a real Callable, arity from the method list (shared) -----------
func _method_handle() -> void:
	var h = holder.kotlin_hello
	var h_type := typeof(h)
	var h_valid := false
	var h_args := -1
	var h_call = null
	if h_type == TYPE_CALLABLE:
		h_valid = h.is_valid()
		h_args = h.get_argument_count()
		h_call = h.call()
	_check(h_type == TYPE_CALLABLE, "kotlin_hello attribute type=%s want=CALLABLE" % str(h_type))
	_check(h_valid, "kotlin_hello handle is not valid")
	_check(h_args == 0, "kotlin_hello handle args=%s want=0" % str(h_args))
	_check(str(h_call) == "hello", "kotlin_hello handle call=%s want=hello" % str(h_call))
	print("MEMBER_META_HELLO type=", h_type, " valid=", h_valid, " args=", h_args, " call=", h_call)
	var a = holder.kotlin_add
	var a_type := typeof(a)
	var a_args := -1
	var a_call = null
	if a_type == TYPE_CALLABLE:
		a_args = a.get_argument_count()
		a_call = a.call(3, 4)
	_check(a_type == TYPE_CALLABLE, "kotlin_add attribute type=%s want=CALLABLE" % str(a_type))
	_check(a_args == 2, "kotlin_add handle args=%s want=2" % str(a_args))
	_check(int(a_call) == 7, "kotlin_add handle call(3,4)=%s want=7" % str(a_call))
	print("MEMBER_META_ADD type=", a_type, " args=", a_args, " call=", a_call)

# --- 2.14 a signal name read as an attribute yields a real Signal, not a Callable (shared) -------------------------
func _signal_handle() -> void:
	var s = holder.kotlin_pinged
	var s_type := typeof(s)
	var s_name := ""
	if s_type == TYPE_SIGNAL:
		s_name = str(s.get_name())
	_check(s_type == TYPE_SIGNAL, "kotlin_pinged attribute type=%s want=SIGNAL" % str(s_type))
	_check(s_name == "kotlin_pinged", "kotlin_pinged signal name=%s want=kotlin_pinged" % s_name)
	print("MEMBER_META_SIGNAL type=", s_type, " name=", s_name)

# --- 2.14 a declared property still reads its String value once more names resolve (shared) ------------------------
func _property_handle() -> void:
	var p = holder.label
	var p_type := typeof(p)
	_check(p_type == TYPE_STRING, "label attribute type=%s want=STRING" % str(p_type))
	_check(str(p) == "membermeta", "label=%s want=membermeta" % str(p))
	print("MEMBER_META_PROP type=", p_type, " label=", p)

# --- 2.14 the GDScript twin's own native attribute access anchors the same contract (data) -------------------------
func _twin_handles() -> void:
	var th = self.twin_hello
	var ta = self.twin_add
	var ts = self.twin_pinged
	var tp = self.twin_label
	var th_args := -1
	var ta_args := -1
	if typeof(th) == TYPE_CALLABLE:
		th_args = th.get_argument_count()
	if typeof(ta) == TYPE_CALLABLE:
		ta_args = ta.get_argument_count()
	print("MEMBER_META_TWIN hello_type=", typeof(th), " hello_args=", th_args, " add_args=", ta_args, " signal_type=", typeof(ts), " prop_type=", typeof(tp))