extends Node

const KOTLIN := "res://scripts/debug_store.kt"
const MANAGED := "res://scripts/MixedDebug.cs"

var kotlin: Node
var managed: Node
var failures := 0
var samples := 0

func _ready() -> void:
	kotlin = Node.new()
	managed = Node.new()
	add_child(kotlin)
	add_child(managed)
	kotlin.set_script(load(KOTLIN))
	managed.set_script(load(MANAGED))
	if not kotlin.has_method("debug_capture") or not managed.has_method("mixed_outer"):
		_require(false, "one of the two loaded scripts cannot run")
	else:
		var answer: Variant = kotlin.call("debug_capture", mixed_bridge_outer, "outer", 5)
		_require(answer == "fired=true note=outer times=5" and samples == 1, "full mixed chain did not return")
		var after := _language(Engine.capture_script_backtraces(true), "Kotlin")
		_require(after != null and after.is_empty(), "Kotlin frames survived return")
		print("CSHARP_MIXED_AFTER kotlin_empty=", after != null and after.is_empty())
	kotlin.free()
	managed.free()
	print("CSHARP_MIXED_RESULT failures=", failures)
	get_tree().quit(0 if failures == 0 else 1)

func mixed_bridge_outer(note: String, times: int) -> void:
	_require(note == "outer" and times == 5, "outer Kotlin callback arguments")
	managed.call("mixed_outer", mixed_between, "middle")

func mixed_between(note: String) -> void:
	_require(note == "middle", "outer C# callback argument")
	var answer: Variant = kotlin.call("debug_capture", mixed_bridge_inner, "inner", 7)
	_require(answer == "fired=true note=inner times=7", "inner Kotlin call did not return")

func mixed_bridge_inner(note: String, times: int) -> void:
	_require(note == "inner" and times == 7, "inner Kotlin callback arguments")
	managed.call("mixed_inner", mixed_sample, "sample")

func mixed_sample(marker: String) -> void:
	samples += 1
	_require(marker == "sample", "inner C# callback argument")
	var all := Engine.capture_script_backtraces(true)
	for trace in all:
		print("CSHARP_MIXED_LANGUAGE name=", trace.get_language_name(), " frames=", trace.get_frame_count())
	var kt := _language(all, "Kotlin")
	var cs := _language(all, "C#")
	var gd := _language(all, "GDScript")
	_require(kt != null and cs != null and gd != null, "engine did not expose one trace per language")
	if kt == null or cs == null or gd == null:
		return
	_require(kt.get_frame_count() == 2, "Kotlin frame count")
	if kt.get_frame_count() == 2:
		for frame in 2:
			var note: Variant = _local(kt, frame, "note")
			var times: Variant = _local(kt, frame, "times")
			print("CSHARP_MIXED_KOTLIN frame=", frame, " function=", kt.get_frame_function(frame),
				" line=", kt.get_frame_line(frame), " note=", note, " times=", times)
			_require(kt.get_frame_function(frame) == "debug_capture" and kt.get_frame_file(frame) == KOTLIN
				and kt.get_frame_line(frame) > 0, "Kotlin frame coordinate")
			_require(note == ["inner", "outer"][frame] and times == [7, 5][frame], "Kotlin per-frame locals")
	var inner := _frame(cs, "mixed_inner")
	var outer := _frame(cs, "mixed_outer")
	_require(inner >= 0 and outer > inner, "C# user frames missing or reversed")
	if inner >= 0 and outer > inner:
		for frame in [inner, outer]:
			print("CSHARP_MIXED_CSHARP frame=", frame, " function=", cs.get_frame_function(frame),
				" line=", cs.get_frame_line(frame), " locals=", cs.get_local_variable_count(frame))
			_require(cs.get_frame_line(frame) > 0 and cs.get_frame_file(frame).ends_with("MixedDebug.cs")
				and cs.get_local_variable_count(frame) == 0, "official C# frame source/locals contract")
	var previous := -1
	for method in ["mixed_sample", "mixed_bridge_inner", "mixed_between", "mixed_bridge_outer", "_ready"]:
		var frame := _frame(gd, method)
		_require(frame > previous, "missing or out-of-order GDScript frame " + method)
		if frame >= 0:
			previous = frame
			print("CSHARP_MIXED_GDSCRIPT frame=", frame, " function=", gd.get_frame_function(frame),
				" line=", gd.get_frame_line(frame))
	var no_variables := _language(Engine.capture_script_backtraces(false), "Kotlin")
	_require(no_variables != null and no_variables.get_frame_count() == 2
		and no_variables.get_local_variable_count(0) == 0 and no_variables.get_local_variable_count(1) == 0,
		"capture without variables exposed locals or lost frames")

func _language(traces: Array, name: String) -> ScriptBacktrace:
	for trace in traces:
		if trace.get_language_name() == name:
			return trace
	return null

func _frame(trace: ScriptBacktrace, method: String) -> int:
	for index in trace.get_frame_count():
		if trace.get_frame_function(index).contains(method):
			return index
	return -1

func _local(trace: ScriptBacktrace, frame: int, name: String) -> Variant:
	for index in trace.get_local_variable_count(frame):
		if trace.get_local_variable_name(frame, index) == name:
			return trace.get_local_variable_value(frame, index)
	return null

func _require(value: bool, reason: String) -> void:
	if not value:
		failures += 1
		print("CSHARP_MIXED_FAIL ", reason)
