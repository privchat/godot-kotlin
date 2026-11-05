extends Node2D

# P5-6 (matrix 6.7) — a Kotlin script emits its signal from a worker thread. The handler must run on the main thread
# with the arguments the worker passed, delivered after the emitting call returned (a queued emission), and nothing on
# the worker may touch the connection list.

var failures := 0
var heard := []
var main_id := 0

func _check(condition: bool, group: String, detail: String) -> void:
	if not condition:
		failures += 1
		print("THREAD_SIGNAL_FAIL ", group, ": ", detail)

func _ready() -> void:
	main_id = OS.get_thread_caller_id()
	var store := Node2D.new()
	store.set_script(load("res://scripts/signal_store.kt"))
	add_child(store)
	store.connect("kotlin_pair", func(amount, extra): heard.append([amount, extra, OS.get_thread_caller_id()]))
	# A: from the main thread the emission is synchronous, as before.
	store.call("kotlin_pair", 1, 2)
	_check(heard.size() == 1 and heard[0][2] == main_id, "A", "main-thread emission: %s" % str(heard))
	# B: from a worker.
	var worker := Thread.new()
	var returned_before_delivery := []
	worker.start(func():
		store.call("kotlin_pair", 7, 8)
		returned_before_delivery.append(heard.size()))
	worker.wait_to_finish()
	for i in 5:
		await get_tree().process_frame
	print("THREAD_SIGNAL heard=", heard, " main=", main_id, " returned_with=", returned_before_delivery)
	_check(heard.size() == 2, "B", "the worker's emission was heard %d time(s)" % (heard.size() - 1))
	if heard.size() == 2:
		_check(heard[1][0] == 7 and heard[1][1] == 8, "B", "arguments arrived as %s" % str(heard[1]))
		_check(heard[1][2] == main_id, "B", "the handler ran on thread %d, not the main thread %d" % [heard[1][2], main_id])
	_check(returned_before_delivery == [1], "B", "the emission was delivered before the worker's call returned: %s" % str(returned_before_delivery))
	var probe = KotlinScript.new()
	print("THREAD_SIGNAL_LEDGER ", str(probe.probe_state()).get_slice("sig_emits=", 1).get_slice(" ", 0), " deferred=",
		str(probe.probe_state()).get_slice("sig_emit_deferred=", 1).get_slice(" ", 0))
	store.queue_free()
	print("THREAD_SIGNAL_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "thread_signal_probe", failures)
