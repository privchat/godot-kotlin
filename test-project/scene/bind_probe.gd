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
	for connection in store.get_signal_connection_list("pinged"):
		store.disconnect("pinged", connection["callable"])
	store.call("kotlin_clear")
	# E: an interrupted emission — the middle of three bound Kotlin connections throws. The two around it still run,
	# in order, with their own bound tails; the throwing body ran up to its error and nothing propagates to the emitter.
	store.connect("pinged", Callable(store, "kotlin_bound").bind("first", 1))
	store.connect("pinged", Callable(store, "kotlin_bound_throw").bind("boom", 2))
	# (Two binds of one method are one callable to `connect`, so each connection names its own method.)
	store.connect("pinged", Callable(store, "kotlin_bound_last").bind("third", 3))
	var failed_before := int(str(probe.probe_state()).get_slice("sig_emit_handler_failed=", 1).get_slice(" ", 0))
	var emitted = store.call("pinged", 8)
	_check(store.call("kotlin_log") == "method:8:first:1|throw:8:boom:2|last:8:third:3",
		"E: the interrupted emission delivered %s" % store.call("kotlin_log"))
	_check(emitted == null and store.call("kotlin_state").begins_with("script=BindStore"),
		"E: the emitting Kotlin method did not return normally: %s" % str(emitted))
	store.call("pinged", 9)
	_check(str(store.call("kotlin_log")).ends_with("method:9:first:1|throw:9:boom:2|last:9:third:3"),
		"E: the emission after the interruption delivered %s" % store.call("kotlin_log"))
	var failed_after := int(str(probe.probe_state()).get_slice("sig_emit_handler_failed=", 1).get_slice(" ", 0))
	_check(failed_after == failed_before + 2, "E: sig_emit_handler_failed went %d → %d, not +2" % [failed_before, failed_after])
	for connection in store.get_signal_connection_list("pinged"):
		store.disconnect("pinged", connection["callable"])
	store.call("kotlin_clear")
	# F: a handler frees the receiver of a *later* bound Kotlin connection during the same emission. The later
	# connection must not reach the freed receiver's body, and the emitter keeps working afterwards.
	var victim = load("res://scripts/bind_store.kt").new()
	var victim_id: int = victim.get_instance_id()
	store.connect("pinged", (func(amount, tag): if is_instance_id_valid(victim_id): instance_from_id(victim_id).free()).bind("kill"))
	store.connect("pinged", Callable(victim, "kotlin_bound").bind("victim", 4))
	store.connect("pinged", Callable(store, "kotlin_bound").bind("after", 5))
	var victim_hits_before := str(probe.probe_state()).get_slice("kotlin_bound:", 1).get_slice(",", 0).get_slice(" ", 0)
	store.call("pinged", 10)
	var victim_hits_after := str(probe.probe_state()).get_slice("kotlin_bound:", 1).get_slice(",", 0).get_slice(" ", 0)
	_check(not is_instance_id_valid(victim_id), "F: the handler did not free the victim")
	_check(store.call("kotlin_log") == "method:10:after:5", "F: the emission around the freed receiver delivered %s" % store.call("kotlin_log"))
	_check(int(victim_hits_after) == int(victim_hits_before) + 1, "F: kotlin_bound ran %s → %s times (only the store's `after` should)" % [victim_hits_before, victim_hits_after])
	store.call("pinged", 11)
	_check(str(store.call("kotlin_log")).ends_with("method:11:after:5"), "F: the emitter stopped working: %s" % store.call("kotlin_log"))
	# G: the rest of the Callable surface from Kotlin (matrix 2.14) — name, remaining arity, object, deferred call.
	for connection in store.get_signal_connection_list("pinged"):
		store.disconnect("pinged", connection["callable"])
	store.call("kotlin_clear")
	var plain_info: String = store.call("kotlin_callable_info", Callable(store, "kotlin_bound"))
	var bound_info: String = store.call("kotlin_callable_info", Callable(store, "kotlin_bound").bind("tag", 7))
	print("BIND_CALLABLE_INFO ", plain_info, " / ", bound_info)
	_check(plain_info == "method=kotlin_bound args=3 object=%d" % store.get_instance_id(), "G: a plain callable read %s" % plain_info)
	_check(bound_info == "method=kotlin_bound args=1 object=%d" % store.get_instance_id(), "G: a bound callable read %s" % bound_info)
	var queued = store.call("kotlin_defer", Callable(store, "kotlin_bound").bind("later", 2), 6)
	_check(queued == true and store.call("kotlin_log") == "", "G: callDeferred ran at once or failed: %s / %s" % [str(queued), store.call("kotlin_log")])
	await get_tree().process_frame
	_check(store.call("kotlin_log") == "method:6:later:2", "G: the deferred call delivered %s" % store.call("kotlin_log"))
	# H: bind/unbind from Kotlin (matrix 2.14) — a new Callable now, one kept across frames, and one that drops an
	# argument.
	store.call("kotlin_clear")
	var now_answer: String = store.call("kotlin_bind_now", Callable(store, "kotlin_bound"))
	_check(now_answer == "ran=true left=1" and store.call("kotlin_log") == "method:4:now:3", "H: Kotlin bind answered %s, log %s" % [now_answer, store.call("kotlin_log")])
	store.call("kotlin_clear")
	store.call("kotlin_keep_bound", Callable(store, "kotlin_bound"))
	await get_tree().process_frame
	await get_tree().process_frame
	_check(store.call("kotlin_fire_kept", 8) == true and store.call("kotlin_log") == "method:8:kept:1", "H: the kept bound Callable delivered %s" % store.call("kotlin_log"))
	store.call("kotlin_clear")
	var unbind_answer: String = store.call("kotlin_unbind_one", Callable(store, "kotlin_bound"))
	_check(unbind_answer == "ran=true" and store.call("kotlin_log") == "method:5:x:6", "H: Kotlin unbind answered %s, log %s" % [unbind_answer, store.call("kotlin_log")])
	store.call("kotlin_clear")
	_check(store.call("kotlin_call_narrow", Callable(store, "kotlin_bound")) == true and store.call("kotlin_log") == "method:7:narrow:2",
		"H: Kotlin Int arguments were not widened: %s" % store.call("kotlin_log"))
	var handout_info: String = store.call("kotlin_handout_info")
	_check(handout_info == "handout_object=true valid=true", "G: a Kotlin-made callable read %s" % handout_info)
	store.free()
	print("BIND_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "bind_probe", failures)
