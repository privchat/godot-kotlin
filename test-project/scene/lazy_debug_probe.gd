extends Node

var failures := 0
var observed := {}

func _capture() -> void:
	for trace in Engine.capture_script_backtraces(true):
		if trace.get_language_name() != "Kotlin" or trace.is_empty():
			continue
		observed.clear()
		for index in trace.get_member_variable_count(0):
			observed[trace.get_member_variable_name(0, index)] = trace.get_member_variable_value(0, index)

func _check(answer: bool, message: String) -> void:
	if not answer:
		failures += 1
		print("LAZY_DEBUG_FAIL ", message)

func _ready() -> void:
	var source := load("res://scripts/lazy_debug_store.kt")
	var store := Node.new()
	var observer := Node.new()
	store.set_script(source)
	observer.set_script(source)
	_check(store.call("debug_capture", _capture) == 0, "capture initialized a lazy property")
	_check(observed.get("captured") == "<lazy: not initialized>" and observed.get("cold") == "<lazy: not initialized>",
		"parenthesized or qualified lazy did not report its uninitialized marker")
	print("LAZY_DEBUG_COLD captured=", observed.get("captured"), " cold=", observed.get("cold"))
	_check(store.call("debug_initialize") == 1, "initializer did not run exactly once")
	_check(store.call("debug_capture", _capture) == 1, "member capture changed initializer count")
	_check(observed.get("captured") == "captured-lazy-value" and observed.get("cold") == "<lazy: not initialized>",
		"initialized value or untouched private delegate was wrong")
	print("LAZY_DEBUG_WARM captured=", observed.get("captured"), " cold=", observed.get("cold"))
	_check(store.call("debug_initialize") == 1, "cached lazy value was recomputed")
	store.set_script(null)
	var live_detach: int = observer.call("debug_collect")
	print("LAZY_DEBUG_DETACH live=", live_detach)
	_check(live_detach == 100, "detached captured owner or lazy value remained live")
	store.set_script(source)
	_check(store.call("debug_initialize") == 1, "fresh attachment reused old lazy state")
	store.set_script(load("res://scripts/lazy_failed_store.kt"))
	store.set_script(source)
	_check(store.call("debug_capture", _capture) == 0, "script replacement reused initialized lazy state")
	var live_replace: int = observer.call("debug_collect")
	print("LAZY_DEBUG_REPLACE live=", live_replace)
	_check(live_replace == 200, "replacement retained the previous initialized owner")
	store.free()
	var live_destroy: int = observer.call("debug_collect")
	print("LAZY_DEBUG_DESTROY live=", live_destroy)
	_check(live_destroy == 100, "destroyed script owner remained live")
	var failed := Node.new()
	observer.call("debug_fail_next")
	failed.set_script(load("res://scripts/lazy_failed_store.kt"))
	_check(not failed.has_method("debug_collect") and not failed.has_method("kotlin_state"),
		"failed constructor retained an attached script instance")
	failed.free()
	var live_failed_ctor: int = observer.call("debug_collect")
	print("LAZY_DEBUG_FAILED_CTOR live=", live_failed_ctor)
	_check(live_failed_ctor == 100, "failed constructor left its captured owner live")
	observer.free()
	print("LAZY_DEBUG_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)
