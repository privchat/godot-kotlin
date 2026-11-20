extends Node

const STDOUT := "KOTLIN_LOGGER_PROBE_STDOUT"
const STDERR := "KOTLIN_LOGGER_PROBE_STDERR"
const WARNING := "KOTLIN_LOGGER_PROBE_WARNING"
const CONCURRENT := "KOTLIN_LOGGER_PROBE_CONCURRENT_"
const CALLBACKS_PER_PRODUCER := 16
const ProbeResult := preload("res://scene/probe_result.gd")

var failures := 0


# Independent receiver for comparing the whole record. Backtrace details vary among export variants, so compare
# to the backtraces Godot hands another registered Logger in this same dispatch instead of freezing a frame count.
class TwinLogger extends Logger:
	var events := PackedStringArray()
	var _event_lock := Mutex.new()

	func _log_message(message: String, error: bool) -> void:
		var text := message.trim_suffix("\n").trim_suffix("\r")
		if text == "KOTLIN_LOGGER_PROBE_STDOUT" or text == "KOTLIN_LOGGER_PROBE_STDERR":
			_record("message|%s|%s" % [text, str(error)])
		elif text.begins_with(CONCURRENT):
			_record("concurrent|%s|%s|%s" % [text, str(error), str(Thread.is_main_thread())])

	func _log_error(function: String, file: String, line: int, code: String, rationale: String,
			editor_notify: bool, error_type: int, backtraces: Array[ScriptBacktrace]) -> void:
		if code != "KOTLIN_LOGGER_PROBE_WARNING":
			return
		var frames := PackedStringArray()
		for trace in backtraces:
			frames.append("%s=%d" % [trace.get_language_name(), trace.get_frame_count()])
		_record("error|%s|%s|%d|%s|%s|%s|%d|%s" % [
			function, file, line, code, rationale, str(editor_notify), error_type, ",".join(frames)])


	func _record(event: String) -> void:
		_event_lock.lock()
		events.append(event)
		_event_lock.unlock()


func _ready() -> void:
	_exercise_registration()
	print("LOGGER_VIRTUALS_RESULT failures=", failures)
	ProbeResult.finish(get_tree(), "logger_virtuals_probe", failures)


func _exercise_registration() -> void:
	var script := load("res://scripts/kotlin_probe_logger.kt") as Script
	if script == null:
		_check(false, "Kotlin Logger script did not load")
		return
	var initial_logger := Logger.new()
	initial_logger.set_script(script)
	if not initial_logger.has_method("kotlin_logger_events"):
		_check(false, "Kotlin Logger script could not be attached")
		return
	var twin := TwinLogger.new()
	var logger_ref: WeakRef = weakref(initial_logger)
	OS.add_logger(initial_logger)
	OS.add_logger(twin)
	initial_logger = null
	var logger := logger_ref.get_ref() as Logger
	if logger == null:
		OS.remove_logger(twin)
		_check(false, "registered logger unavailable")
		return

	_emit_marked_logs()
	var before := str(logger.call("kotlin_logger_events"))
	OS.remove_logger(logger)
	_emit_marked_logs()
	var detached := str(logger.call("kotlin_logger_events"))
	OS.add_logger(logger)
	_emit_marked_logs()
	var reattached := str(logger.call("kotlin_logger_events"))
	OS.remove_logger(logger)
	OS.remove_logger(twin)

	var events := before.split("\n", false)
	_check(twin.events.size() == 9, "GDScript logger did not receive all three dispatches: %s" % [twin.events])
	_check(events.size() == 3, "Kotlin logger did not receive the three registered callbacks: %s" % before)
	if events.size() == 3:
		_check(events[0] == ("message|%s|false" % STDOUT), "stdout payload or flag: %s" % events[0])
		_check(events[1] == ("message|%s|true" % STDERR), "stderr payload or flag: %s" % events[1])
		var error := events[2].split("|")
		var structured := error.size() == 9
		if structured:
			structured = error[0] == "error" and not error[1].is_empty() and not error[2].is_empty() \
				and int(error[3]) > 0 and error[4] == WARNING and error[5].is_empty() and error[6] == "false" \
				and int(error[7]) == Logger.ERROR_TYPE_WARNING and "GDScript=" in error[8]
		_check(structured, "structured warning metadata or typed backtrace: %s" % events[2])
	_check(detached == before, "unregistered Kotlin logger received callbacks")
	if twin.events.size() == 9:
		var twin_first := "\n".join(twin.events.slice(0, 3))
		var twin_third := "\n".join(twin.events.slice(6, 9))
		_check(before == twin_first, "Kotlin and GDScript records differ: %s / %s" % [before, twin_first])
		_check(reattached == before + "\n" + twin_third, "registration again did not add the same callback set")
	print("LOGGER_VIRTUALS_DISPATCH registered=", events.size(), " absent=", detached == before,
		" twice=", reattached.split("\n", false).size(), " twin=", twin.events.size())
	_exercise_concurrent_dispatch(logger, twin)
	logger = null
	var released := logger_ref.get_ref() == null
	print("LOGGER_VIRTUALS_RELEASE immediate=", released)
	# A C# RefCounted wrapper can remain alive until managed collection. Registry removal is proven above
	# by the absence of further events. The Kotlin bridge still has to release immediately.
	if script.resource_path.ends_with(".kt"):
		_check(released, "unregistered Kotlin logger still held")


func _exercise_concurrent_dispatch(logger: Logger, twin: TwinLogger) -> void:
	var before := str(logger.call("kotlin_logger_events")).split("\n", false).size()
	var twin_before := twin.events.size()
	var gate := Semaphore.new()
	var ready := Semaphore.new()
	var workers: Array[Thread] = []
	# The engine logger registry is kept stable while workers may dispatch.
	OS.add_logger(logger)
	OS.add_logger(twin)
	for producer in range(2):
		var worker := Thread.new()
		var status := worker.start(func():
			ready.post()
			gate.wait()
			for sequence in range(CALLBACKS_PER_PRODUCER):
				printraw("%s%d_%d\n" % [CONCURRENT, producer, sequence])
		)
		_check(status == OK, "concurrent producer %d failed to start: %d" % [producer, status])
		if status == OK:
			workers.append(worker)
	for _worker in workers:
		ready.wait()
	for _worker in workers:
		gate.post()
	for sequence in range(CALLBACKS_PER_PRODUCER):
		printraw("%s2_%d\n" % [CONCURRENT, sequence])
	for worker in workers:
		worker.wait_to_finish()
	OS.remove_logger(logger)
	OS.remove_logger(twin)

	var expected := PackedStringArray()
	for producer in range(3):
		for sequence in range(CALLBACKS_PER_PRODUCER):
			expected.append("concurrent|%s%d_%d|false|%s" % [CONCURRENT, producer, sequence, str(producer == 2)])
	expected.sort()
	var kotlin_events := str(logger.call("kotlin_logger_events")).split("\n", false).slice(before)
	var twin_events := twin.events.slice(twin_before)
	kotlin_events.sort()
	twin_events.sort()
	_check(kotlin_events == expected, "Kotlin concurrent callbacks lost, duplicated, or ran on the wrong thread")
	_check(twin_events == expected, "GDScript concurrent callback control did not match the producer set")
	print("LOGGER_VIRTUALS_CONCURRENT workers=", workers.size(), " receiver=", kotlin_events.size(),
		" twin=", twin_events.size(), " exact=", kotlin_events == expected and twin_events == expected)


func _emit_marked_logs() -> void:
	printraw(STDOUT + "\n")
	printerr(STDERR)
	push_warning(WARNING)


func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("LOGGER_VIRTUALS_FAIL ", detail)
