extends Node

# Matrix 5.1/5.7 — run by the editor (`dev.py verify-editor-debug-panel`) under its remote debugger. The editor probe
# sets two breakpoints through `EditorDebuggerSession.set_breakpoint` (the call the script editor's gutter makes) once
# this process has connected; this scene waits until both have arrived, then makes the same calls as break_probe.gd:
# `kotlin_outer` → a GDScript callable → `kotlin_inner`. The editor's Debugger panel shows the stops and continues.

const STORE := "res://scripts/break_store.kt"

var failures := 0

func _line_of(needle: String) -> int:
	var lines := FileAccess.get_file_as_string(STORE).split("\n")
	for i in lines.size():
		if lines[i].contains(needle):
			return i + 1
	return -1

func _ready() -> void:
	var outer := _line_of("fun kotlin_outer(")
	var inner := _line_of("fun kotlin_inner(")
	print("BREAK_PANEL lines outer=", outer, " inner=", inner, " debugger active=", EngineDebugger.is_active())
	for i in 600:
		if EngineDebugger.is_breakpoint(outer, STORE) and EngineDebugger.is_breakpoint(inner, STORE):
			break
		await get_tree().process_frame
	if not (EngineDebugger.is_breakpoint(outer, STORE) and EngineDebugger.is_breakpoint(inner, STORE)):
		failures += 1
		print("BREAK_PANEL_FAIL the editor's breakpoints never arrived")
	var store = load(STORE).new()
	store.set("label", "under-editor")
	var hook := func(value): return store.call("kotlin_inner", value)
	var answer: String = store.call("kotlin_outer", "panel", 4, hook)
	print("BREAK_PANEL_ANSWER ", answer, " state=", store.call("kotlin_state"))
	if answer != "outer:panel:4:true":
		failures += 1
		print("BREAK_PANEL_FAIL the calls answered %s" % answer)
	store.free()
	print("BREAK_PANEL_RESULT failures=", failures)
	# The remote debugger sends prints in its per-frame flush; quitting at once would drop the last ones.
	for i in 30:
		await get_tree().process_frame
	get_tree().quit(1 if failures else 0)
