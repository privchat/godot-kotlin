extends Node

# Phase 1 acceptance driver. Prints machine-checkable PHASE1_* lines and quits non-zero on failure.

const EXPECTED := "Hello from Kotlin/Native"

func _ready() -> void:
	print("PHASE1_BEGIN godot=", Engine.get_version_info().get("string", "?"))

	if not ClassDB.class_exists("NativeHello"):
		_fail("NativeHello not registered")
		return
	print("PHASE1_CLASS_REGISTERED=true")

	# 1. Instantiable, and reports its own class.
	var obj = NativeHello.new()
	print("PHASE1_INSTANCE_CLASS=", obj.get_class())
	print("PHASE1_IS_OBJECT=", obj is Object)

	# 2. Method returning a String across the Variant boundary.
	var msg: String = obj.hello()
	print("PHASE1_HELLO=", msg)
	print("PHASE1_HELLO_TYPE=", typeof(msg), " (STRING=", TYPE_STRING, ")")
	if msg != EXPECTED:
		_fail("hello() returned '%s'" % msg)
		return
	print("PHASE1_HELLO_MATCH=true")

	# 3. Same value on every call, and from independent instances.
	var a = NativeHello.new()
	var b = NativeHello.new()
	if a.hello() != EXPECTED or b.hello() != EXPECTED:
		_fail("repeat calls disagree")
		return
	print("PHASE1_REPEATABLE=true")

	# 4. has_method / call() through the generic Object path.
	print("PHASE1_HAS_METHOD=", obj.has_method("hello"))
	print("PHASE1_CALL_VARIANT=", obj.call("hello"))
	if obj.call("hello") != EXPECTED:
		_fail("Object.call(hello) mismatch")
		return

	# 5. Batch create -> call -> free, exercising create_instance/free_instance.
	var n := 20000
	var keep := []
	for i in n:
		keep.append(NativeHello.new())
	var total := 0
	for o in keep:
		total += o.hello().length()
	print("PHASE1_STRESS_CREATED=", n, " TOTAL_LEN=", total)
	for o in keep:
		o.free()
	keep.clear()
	await get_tree().process_frame
	print("PHASE1_STRESS_FREED")

	# 6. Churn and watch static memory for leaks.
	var mem_before := OS.get_static_memory_usage()
	for i in 50000:
		var tmp = NativeHello.new()
		tmp.hello()
		tmp.free()
	await get_tree().process_frame
	var mem_after := OS.get_static_memory_usage()
	print("PHASE1_MEM_BEFORE=", mem_before, " MEM_AFTER=", mem_after, " DELTA=", mem_after - mem_before)

	obj.free()
	a.free()
	b.free()
	print("PHASE1_OK")
	get_tree().quit(0)

func _fail(why: String) -> void:
	print("PHASE1_FAIL=", why)
	get_tree().quit(1)
