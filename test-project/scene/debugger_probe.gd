extends Node

# B7b acceptance: the half of Godot's script debugger a GDExtension language can actually answer.
#
# Every debug virtual `ScriptLanguageExtension` declares is a *question about the stack that is running when it
# is asked* (core/object/script_language_extension.h:590-684), so this driver cannot simply call the language and
# read an answer — it has to be inside a Kotlin call while the question is asked. The `hook` argument of each
# `debug_store.kt` method is how: Kotlin invokes it, GDScript runs, and `Engine.capture_script_backtraces(true)`
# then asks our language for the frames, the locals and the members of the call that is still on the stack.
#
# The assertions are on `ScriptBacktrace`'s own accessors rather than on printed text, because that object is
# built by the engine from our answers (core/object/script_backtrace.cpp:77-112) — it is not our registry
# agreeing with itself. The one place printed text is asserted is the engine's error path, where `Logger::log_error`
# formats each language's backtrace itself (core/io/logger.cpp:72-76) and dev.py greps the log for it.
#
# What is deliberately NOT asserted, and why: a `.kt` line breakpoint. A break only happens because the *language*
# calls `ScriptDebugger::debug()` (modules/gdscript/gdscript_vm.cpp:3908-3936), and neither `ScriptDebugger` nor
# `EngineDebugger` is an Object (core/debugger/script_debugger.h:44, core/debugger/engine_debugger.h:43), so no
# GDExtension proc reaches them. `_debug_get_error` has the same problem from the other side: it is registered and
# answered, but its only consumers read it at a break (core/debugger/local_debugger.cpp:136,
# core/debugger/remote_debugger.cpp:423). Case F therefore asserts the *recording* half — that a body which threw
# left the throw's text where `_debug_get_error` would find it — and names the unreachable half rather than
# pretending to have run it.
#
# Two engine error lines are asked for in a debug engine: case E's `push_error`, which is the only way to make the
# engine's own print path ask for our frames, and case F's refusal of a call whose Kotlin body threw. Case F's
# wording comes from `GDScriptFunction::_get_call_error`, which exists only under `#ifdef DEBUG_ENABLED`
# (modules/gdscript/gdscript_vm.cpp:121-176), so a release template prints one line and not two. Both texts are
# listed in dev.py's `expected_errors` and the per-variant count is pinned there, so a third line cannot hide.
#
# This scene runs in the exported products too, and one assertion cannot travel with it. Case B's line check
# re-derives `fun debug_capture(`'s line out of the `.kt` text, and an export packs no `.kt` — that is B6b's whole
# subject — so in a product the driver has nothing to compare the frame's line against. Rather than hard-code a
# number, which would freeze the expectation the first time the method moves, the driver prints which half it is
# (`DEBUGGER_SOURCE`) and each half fails if it drifts into the other; `dev.py` then re-derives the declaration
# line from the build input and requires the *reported* line to match, in every variant. What a product proves on
# its own is weaker and is named as weaker: the answer is a per-method line rather than one constant, which is
# what case F's second method supplies.

const STORE_PATH := "res://scripts/debug_store.kt"
const LANGUAGE := "Kotlin"

var failures := 0
var lang = null
var store = null
var captured = null
var gear = null
var source_text := false
var frame_line_b := -1
var worker_frames := -1
var error_path_delta := -1
var throw_frames := -1
var throw_line := -1

func _ready() -> void:
	print("DEBUGGER_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	var packed := OS.has_feature("template")
	source_text = FileAccess.get_file_as_string(STORE_PATH) != ""
	print("DEBUGGER_SOURCE packed=", int(packed), " source_text=", int(source_text))
	_check(packed or source_text, "A",
		"the source project carries no `.kt` text, so case B's re-derivation of the declaration line compares the frame against nothing")
	_check(not packed or not source_text, "A",
		"the product still carries the `.kt` text, so this run is not the sourceless half case B claims to cover")
	lang = _find_language()
	_check(lang != null, "A", "KotlinScriptLanguage is not enumerated by Engine.get_script_language()")
	if lang == null:
		_finish()
		return
	_check(lang.has_method("probe_debug_state"), "A", "the language object has no probe_debug_state")
	var script = ResourceLoader.load(STORE_PATH)
	_check(script != null, "A", "the driver script did not load")
	if script == null:
		_finish()
		return
	store = Node.new()
	store.set_script(script)
	add_child(store)
	store.set("label", "captured")
	store.set("count", 42)
	store.set("trail", [3, 5, 8])
	store.set("tags", {"hp": "full", "mode": "debug"})
	gear = Resource.new()
	gear.resource_name = "gear-item"
	store.set("gear", gear)
	# Matrix 5.5 — the plain fields are changed by Kotlin itself (no setter crosses for them).
	store.call("debug_bump")
	print("DEBUGGER_STATE_BASE=", lang.probe_debug_state())

	_case_empty()
	_case_frame()
	_case_nested()
	_case_thread()
	_case_error_path()
	_case_throw()
	_finish()

# A: nothing is running, so nothing may be reported. This is the case a shared (non-per-thread) frame stack fails,
# and the case that turns "the counters moved" into "the counters moved because of this call".
func _case_empty() -> void:
	var trace = _kotlin(Engine.capture_script_backtraces(true))
	_check(trace != null, "A", "the capture holds no entry for the Kotlin language")
	if trace == null:
		return
	var frames: int = trace.get_frame_count()
	var globals: int = trace.get_global_variable_count()
	var state: String = lang.probe_debug_state()
	print("DEBUGGER_A frames=", frames, " empty=", trace.is_empty(), " globals=", globals, " state=", state)
	_check(frames == 0, "A", "a capture taken outside any Kotlin call reported %d frame(s)" % frames)
	_check(trace.is_empty(), "A", "is_empty() disagreed with get_frame_count()=%d" % frames)
	_check(globals == 0, "A", "a Kotlin script has no language globals, got %d" % globals)
	_check(_value(state, "depth=") == 0.0, "A", "the language still reports a live frame: %s" % state)
	_check(_value(state, "key_error=") == 0.0, "A", "pthread_key_create failed, so no thread can hold a stack: %s" % state)
	trace = null

# B: one engine→Kotlin call, read back through the engine's own object.
func _case_frame() -> void:
	captured = null
	var answer: String = store.call("debug_capture", gd_capture, "borrowed", 3)
	print("DEBUGGER_B answer=", answer)
	_check(answer == "fired=true note=borrowed times=3", "B", "the call did not report the hook firing: %s" % answer)
	var trace = captured
	_check(trace != null, "B", "the hook never captured a backtrace")
	if trace == null:
		return
	var declared := _declared_line("debug_capture")
	var reported: int = trace.get_frame_line(0)
	var frames: int = trace.get_frame_count()
	print("DEBUGGER_B frames=", frames, " func=", trace.get_frame_function(0), " file=", trace.get_frame_file(0),
		" line=", reported, " declared=", declared)
	_check(frames == 1, "B", "one engine call reported %d frames" % frames)
	if frames != 1:
		captured = null
		return
	frame_line_b = reported
	_check(trace.get_frame_function(0) == "debug_capture", "B", "frame 0 is '%s'" % trace.get_frame_function(0))
	_check(trace.get_frame_file(0) == STORE_PATH, "B", "frame 0 names '%s'" % trace.get_frame_file(0))
	if declared > 0:
		# The source half. The line is read back out of the same file the driver loaded, so this is not "a line
		# number was printed": it is the declaration's own line, which is the only `file:line` a compiled language
		# can report, and it moves with the method instead of being frozen here.
		_check(reported == declared, "B",
			"frame 0 reports line %d, `fun debug_capture(` is on line %d" % [reported, declared])
	else:
		# The product half, which is weaker and says so: no `.kt` text is packed, so nothing in this process can
		# re-derive the declaration line and `dev.py` does it from the build input instead. What is still asserted
		# here is that the answer is a line at all — case F then compares it against a second method's, which is
		# what turns "a positive number" into "a per-method number".
		_check(not source_text, "B",
			"the `.kt` text is present but `_declared_line` found no `fun debug_capture(` in it")
		_check(reported > 0, "B", "a sourceless product reported line %d for the frame" % reported)
	var names := ["hook", "note", "times"]
	_check(trace.get_local_variable_count(0) == names.size(), "B",
		"%d locals for a %d-parameter method" % [trace.get_local_variable_count(0), names.size()])
	for index in names.size():
		_check(trace.get_local_variable_name(0, index) == names[index], "B",
			"local %d is '%s', expected '%s'" % [index, trace.get_local_variable_name(0, index), names[index]])
	_check(_local(trace, 0, "hook") is Callable, "B", "the Callable argument read back as %s" % str(_local(trace, 0, "hook")))
	_check(_local(trace, 0, "note") == "borrowed", "B", "the String argument read back as %s" % str(_local(trace, 0, "note")))
	_check(_local(trace, 0, "times") == 3, "B", "the Int argument read back as %s" % str(_local(trace, 0, "times")))
	var members := [["label", "captured"], ["count", 42], ["trail", [3, 5, 8]], ["tags", {"hp": "full", "mode": "debug"}],
		["gear", gear],
		# Matrix 5.5 — the plain scalar fields after the exports, live values (debug_bump ran), the private `secret`
		# included (P5-66); since P5-115 `lazyTotal` (a `by lazy` nothing has read) shows the not-initialized marker
		# without running its initializer, and since P5-114 `derived` (a non-literal initializer) is read dynamically.
		["hits", 5], ["ratio", 0.25], ["mode", "busy"], ["armed", true], ["small", 10], ["note", "seen"], ["secret", 9],
		["lazyTotal", "<lazy: not initialized>"], ["derived", 1],
		# P5-67 — non-scalar fields through the export readers: a null object, a container, a math struct.
		["buddy", null], ["path", [2, 4]], ["spot", Vector2(1.5, -2.0)],
		# P5-338 — delegates that are not `lazy`: listed by name, value withheld. A row that read through the delegate
		# would run `getValue`, which is why `debug_delegate_reads` has to stay at zero below.
		["counted", "<delegated value>"], ["hidden", "<delegated value>"]]
	_check(trace.get_member_variable_count(0) == members.size(), "B",
		"%d members, expected %d (five @Export, fourteen plain fields): %s" % [trace.get_member_variable_count(0), members.size(),
			str(range(trace.get_member_variable_count(0)).map(func(i): return trace.get_member_variable_name(0, i)))])
	# P5-24 — nested members arrive as the Variants the debugger front end expands: an Array with its elements, a
	# Dictionary with its keys and values, the very Object the field holds (its own properties then readable).
	var trail_value = trace.get_member_variable_value(0, 2)
	_check(trail_value is Array and trail_value.size() == 3 and trail_value[2] == 8, "B", "the List member arrived as %s" % str(trail_value))
	var tags_value = trace.get_member_variable_value(0, 3)
	_check(tags_value is Dictionary and tags_value.get("mode") == "debug", "B", "the Map member arrived as %s" % str(tags_value))
	var gear_value = trace.get_member_variable_value(0, 4)
	_check(gear_value is Resource and gear_value == gear and gear_value.resource_name == "gear-item", "B",
		"the object member arrived as %s" % str(gear_value))
	for index in members.size():
		_check(trace.get_member_variable_name(0, index) == members[index][0], "B",
			"member %d is '%s'" % [index, trace.get_member_variable_name(0, index)])
		_check(trace.get_member_variable_value(0, index) == members[index][1], "B",
			"member '%s' read back as %s" % [members[index][0], str(trace.get_member_variable_value(0, index))])
	# P5-338 — the two delegated rows are in that list, and putting them there must not have run their delegate:
	# `getValue` is the author's code, and a breakpoint is not a place to run it.
	var reads: int = store.call("debug_delegate_reads")
	var delegate_rows := []
	if trace.get_member_variable_count(0) == members.size():
		for index in [members.size() - 2, members.size() - 1]:
			delegate_rows.append([trace.get_member_variable_name(0, index), trace.get_member_variable_value(0, index)])
	print("DEBUGGER_B_DELEGATE reads=", reads, " rows=", str(delegate_rows))
	_check(reads == 0, "B", "listing the members ran a delegated getter %d time(s)" % reads)
	var text: String = trace.format()
	print("DEBUGGER_B_FORMAT=", text.replace("\n", " | "))
	_check(text.contains(LANGUAGE + " backtrace (most recent call first):"), "B", "format() did not name the language: %s" % text)
	# `reported` rather than `declared`, so this runs in both halves: it is the C++ formatter
	# (core/object/script_backtrace.cpp:177-198) agreeing with the GDScript-visible accessor over the same answer,
	# which in the source half is also the declaration's own line and in the product half is the only line there is.
	_check(text.contains("[0] debug_capture (%s:%d)" % [STORE_PATH, reported]), "B", "format() did not carry the frame: %s" % text)
	captured = null

# C: two frames at once. A Kotlin→Kotlin call never crosses the boundary, so the only way to get a second frame is
# for the hook to re-enter the script — which is also the shape that would report the levels the wrong way round.
func _case_nested() -> void:
	captured = null
	var answer: String = store.call("debug_capture", gd_nested, "outer", 1)
	print("DEBUGGER_C answer=", answer)
	var trace = captured
	_check(trace != null, "C", "the inner hook never captured a backtrace")
	if trace == null:
		return
	var frames: int = trace.get_frame_count()
	print("DEBUGGER_C frames=", frames)
	_check(frames == 2, "C", "a re-entrant call reported %d frames" % frames)
	if frames != 2:
		captured = null
		return
	# Both frames are the same method, so the *arguments* are what prove level 0 is the innermost one.
	_check(_local(trace, 0, "note") == "inner", "C", "level 0 read note=%s, so the levels are the wrong way round" % str(_local(trace, 0, "note")))
	_check(_local(trace, 1, "note") == "outer", "C", "level 1 read note=%s" % str(_local(trace, 1, "note")))
	_check(_local(trace, 0, "times") == 2, "C", "level 0 read times=%s" % str(_local(trace, 0, "times")))
	_check(_local(trace, 1, "times") == 1, "C", "level 1 read times=%s" % str(_local(trace, 1, "times")))
	captured = null

# D: a worker thread asks while the main thread is inside a Kotlin call. A single shared stack answers the worker
# with the main thread's frame, which is the bug this case exists to fail on.
func _case_thread() -> void:
	captured = null
	worker_frames = -1
	store.call("debug_capture", gd_thread, "threaded", 1)
	var trace = captured
	print("DEBUGGER_D worker_frames=", worker_frames)
	_check(trace != null, "D", "the hook never captured a backtrace")
	if trace != null:
		_check(trace.get_frame_count() == 1, "D", "the main thread reported %d frames inside its own call" % trace.get_frame_count())
	_check(worker_frames == 0, "D", "a worker thread saw %d Kotlin frame(s) while the main thread held one" % worker_frames)
	captured = null

# E: the engine's own error print. `Logger::log_error` formats every language's backtrace under the error line, so
# this is the path a developer actually reads — and the counter delta is what proves the engine asked rather than
# our own capture in the same hook.
func _case_error_path() -> void:
	captured = null
	error_path_delta = -1
	store.call("debug_capture", gd_error, "errored", 1)
	var trace = captured
	print("DEBUGGER_E error_path_delta=", error_path_delta)
	_check(error_path_delta >= 1, "E", "the engine's error print asked for the stack %d time(s)" % error_path_delta)
	_check(trace != null and trace.get_frame_count() == 1, "E", "the hook did not see its own frame")
	captured = null

# F: a body that throws. The frame has to be gone afterwards — `siCall` pops in a `finally` — and the throw's text
# has to be waiting where `_debug_get_error` would read it. This case also supplies the second method's line, which
# is what a sourceless product compares case B's against.
#
# The call itself is one frame down, in `_throwing_call`, and that is not tidiness. The engine refuses the call and
# GDScript's VM aborts the function that made it: with `store.call("debug_throw", …)` inline here, the `SCRIPT
# ERROR:` below named `at: _case_throw` and *nothing after the call ever ran* — no `DEBUGGER_F` marker, and every
# assertion in this case was dead while the scene still printed `failures=0`. `_ready` went on to `_finish` because
# the abort stops at the frame that holds the bad call, so the assertions have to live one frame up from it.
func _case_throw() -> void:
	captured = null
	throw_frames = -1
	throw_line = -1
	var state_before: String = lang.probe_debug_state()
	_check(not state_before.contains("debug-boom"), "F", "an earlier case already recorded this throw: %s" % state_before)
	var answer = _throwing_call()
	print("DEBUGGER_F answer=", str(answer))
	var state_after: String = lang.probe_debug_state()
	print("DEBUGGER_F state=", state_after)
	print("DEBUGGER_F frames=", throw_frames, " line=", throw_line, " case_b_line=", frame_line_b)
	_check(throw_frames == 1, "F", "the throwing call reported %d frame(s) from inside itself" % throw_frames)
	_check(throw_line > 0, "F", "the throwing frame reported line %d" % throw_line)
	_check(frame_line_b > 0 and throw_line != frame_line_b, "F",
		"debug_throw reported line %d and debug_capture line %d, so the table is carrying one line for every method"
		% [throw_line, frame_line_b])
	_check(_value(state_after, "depth=") == 0.0, "F", "a body that threw left its frame behind: %s" % state_after)
	_check(state_after.contains("Kotlin script DebugStore.debug_throw failed: debug-boom"),
		"F", "the throw was not recorded for _debug_get_error: %s" % state_after)
	var trace = _kotlin(Engine.capture_script_backtraces(true))
	_check(trace != null and trace.get_frame_count() == 0, "F", "the stack still reports a frame after the call returned")
	captured = null
	trace = null

func _throwing_call():
	return store.call("debug_throw", gd_throwing, "boom")

# --- hooks, each one running inside the Kotlin frame it reports on -----------------------

func gd_capture(_note: String, _times: int) -> void:
	captured = _kotlin(Engine.capture_script_backtraces(true))

func gd_nested(_note: String, _times: int) -> void:
	store.call("debug_capture", gd_capture, "inner", 2)

func gd_thread(_note: String, _times: int) -> void:
	captured = _kotlin(Engine.capture_script_backtraces(true))
	var thread := Thread.new()
	thread.start(gd_worker)
	thread.wait_to_finish()

func gd_worker() -> void:
	worker_frames = _frames(_kotlin(Engine.capture_script_backtraces(true)))

func gd_error(_note: String, _times: int) -> void:
	var traces := Engine.capture_script_backtraces(true)
	captured = _kotlin(traces)
	# The Errors panel takes one language. Direct capture returns each language's own stack in the same snapshot.
	if OS.is_debug_build():
		var gdscript = null
		for trace in traces:
			if trace != null and trace.get_language_name() == "GDScript":
				gdscript = trace
				break
		var gd_top := "" if _frames(gdscript) < 1 else str(gdscript.get_frame_function(0))
		var kotlin_top := "" if _frames(captured) < 1 else str(captured.get_frame_function(0))
		print("DEBUGGER_E_MIXED gdscript=", gd_top, " kotlin=", kotlin_top)
		_check(gd_top == "gd_error" and kotlin_top == "debug_capture", "E", "direct capture lost one language")
	var before := _value(lang.probe_debug_state(), "current_stack_info=")
	push_error("debugger_probe: deliberate engine error inside a Kotlin frame")
	error_path_delta = int(_value(lang.probe_debug_state(), "current_stack_info=") - before)

func gd_throwing(_note: String) -> void:
	var trace = _kotlin(Engine.capture_script_backtraces(true))
	throw_frames = _frames(trace)
	throw_line = -1 if throw_frames < 1 else trace.get_frame_line(0)

# --- helpers -----------------------------------------------------------------------------

func _find_language():
	for index in Engine.get_script_language_count():
		var candidate = Engine.get_script_language(index)
		if candidate != null and is_instance_valid(candidate) and candidate.get_class() == "KotlinScriptLanguage":
			print("DEBUGGER_LANGUAGE index=", index, " class=", candidate.get_class())
			return candidate
	return null

func _kotlin(traces):
	for trace in traces:
		if trace != null and trace.get_language_name() == LANGUAGE:
			return trace
	return null

func _frames(trace) -> int:
	return -2 if trace == null else trace.get_frame_count()

func _local(trace, frame: int, name: String):
	for index in trace.get_local_variable_count(frame):
		if trace.get_local_variable_name(frame, index) == name:
			return trace.get_local_variable_value(frame, index)
	return null

# The declaration's own line, read back out of the source file rather than hard-coded, so a moved method moves the
# expectation with it. Answers -1 when there is no text to read, which is what an exported product always hits:
# case B branches on it rather than substituting a number.
func _declared_line(method: String) -> int:
	var lines := FileAccess.get_file_as_string(STORE_PATH).split("\n")
	for index in lines.size():
		if lines[index].find("fun " + method + "(") >= 0:
			return index + 1
	return -1

func _value(state: String, key: String) -> float:
	var index := state.find(key)
	if index < 0:
		return -1.0
	return float(state.substr(index + key.length()).split(" ")[0])

func _finish() -> void:
	print("DEBUGGER_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "debugger_probe", failures)

func _check(condition: bool, case: String, detail: String) -> void:
	if not condition:
		failures += 1
		print("DEBUGGER_FAIL ", case, ": ", detail)
