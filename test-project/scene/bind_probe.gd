extends Node

# P5-20 — matrix 6.11(c): bound arguments reach Kotlin. A Kotlin signal connected to a Kotlin method and to a Kotlin
# closure, each through `.bind("tag", 7)`; then `call_deferred` with the bound callable; then a bound callable whose
# receiver has been freed (`is_valid()` false, a call reaches nothing and the engine reports it).

var failures := 0

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("BIND_FAIL ", detail)

func _ready() -> void:
	var store = load("res://scripts/bind_store.kt").new()
	# A: signal → bound Kotlin method.
	_check(store.connect("pinged", Callable(store, "kotlin_bound").bind("tag", 7)) == OK, "connecting the bound method failed")
	store.call("pinged", 5)
	_check(store.call("kotlin_log") == "method:5:tag:7", "A: the bound method got %s" % store.call("kotlin_log"))
	store.call("kotlin_clear")
	for connection in store.get_signal_connection_list("pinged"):
		store.disconnect("pinged", connection["callable"])
	# B: signal → bound Kotlin closure (a Kotlin handout, bound on the GDScript side).
	var closure: Callable = store.call("kotlin_make_args")
	_check(store.connect("pinged", closure.bind("tag", 7)) == OK, "connecting the bound closure failed")
	store.call("pinged", 6)
	_check(store.call("kotlin_log") == "closure:6:tag:7", "B: the bound closure got %s" % store.call("kotlin_log"))
	store.call("kotlin_clear")
	# C: call_deferred on the bound callables — nothing now, the same values next frame.
	Callable(store, "kotlin_bound").bind("later", 9).call_deferred(1)
	closure.bind("later", 9).call_deferred(2)
	_check(store.call("kotlin_log") == "", "C: a deferred call ran immediately: %s" % store.call("kotlin_log"))
	await get_tree().process_frame
	_check(store.call("kotlin_log") == "method:1:later:9|closure:2:later:9", "C: the deferred calls delivered %s" % store.call("kotlin_log"))
	# D: the receiver of a bound connection dies. The engine drops the connection with the object, so the next
	# emission reaches no Kotlin body (a direct GDScript call on the dead callable would be a script error instead).
	var other = load("res://scripts/bind_store.kt").new()
	var dead := Callable(other, "kotlin_bound").bind("gone", 1)
	_check(store.connect("pinged", dead) == OK, "D: connecting to the doomed receiver failed")
	var probe = KotlinScript.new()
	var hits_before := str(probe.probe_state()).get_slice("kotlin_bound:", 1).get_slice(",", 0).get_slice(" ", 0)
	other.free()
	_check(not dead.is_valid(), "D: a bound callable on a freed receiver still answers is_valid()")
	var left := 0
	for connection in store.get_signal_connection_list("pinged"):
		if connection["callable"] == dead:
			left += 1
	_check(left == 0, "D: the connection to the freed receiver survived it")
	store.call("pinged", 3)
	var hits_after := str(probe.probe_state()).get_slice("kotlin_bound:", 1).get_slice(",", 0).get_slice(" ", 0)
	_check(hits_before == hits_after, "D: an emission reached the freed receiver's Kotlin body (%s → %s)" % [hits_before, hits_after])
	_check(str(store.call("kotlin_log")).find("gone") < 0, "D: the store logged a call meant for the freed receiver")
	store.free()
	print("BIND_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "bind_probe", failures)
