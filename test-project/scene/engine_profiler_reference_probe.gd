extends Node

const PROFILE_NAME := &"beta3_reference"
const SCRIPT := "res://scripts/kotlin_engine_profiler.kt"

var failures := 0


func _ready() -> void:
	var debug := EngineDebugger.is_active()
	if not debug:
		print("ENGINE_PROFILER_REFERENCE_RESULT failures=1")
		get_tree().quit(1)
		return
	for round in 2:
		await _cycle(round)
	print("ENGINE_PROFILER_REFERENCE_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "engine_profiler_reference_probe", failures)


func _cycle(round: int) -> void:
	var profiler := EngineProfiler.new()
	profiler.set_script(load(SCRIPT))
	EngineDebugger.register_profiler(PROFILE_NAME, profiler)
	var registered := EngineDebugger.has_profiler(PROFILE_NAME) and not EngineDebugger.is_profiling(PROFILE_NAME)
	EngineDebugger.profiler_add_frame_data(PROFILE_NAME, [-1])
	var before := _state(profiler)
	EngineDebugger.profiler_enable(PROFILE_NAME, true, ["profile Ω", 43])
	EngineDebugger.profiler_add_frame_data(PROFILE_NAME, [12, "frame 初", true])
	for frame in 4:
		await get_tree().process_frame
	var active := EngineDebugger.is_profiling(PROFILE_NAME)
	var enabled := _state(profiler)

	if round == 0:
		EngineDebugger.profiler_enable(PROFILE_NAME, false)
		EngineDebugger.profiler_add_frame_data(PROFILE_NAME, [-1])
		await get_tree().process_frame
		EngineDebugger.unregister_profiler(PROFILE_NAME)
	else:
		# Active unregister must deliver precisely one disable.
		EngineDebugger.unregister_profiler(PROFILE_NAME)
	var disabled := _state(profiler)
	for frame in 2:
		await get_tree().process_frame
	var final_state := _state(profiler)
	var removed := not EngineDebugger.has_profiler(PROFILE_NAME) and not EngineDebugger.is_profiling(PROFILE_NAME)
	var shape := before.size() == 7 and enabled.size() == 7 and disabled.size() == 7 and final_state.size() == 7
	var payload: bool = shape and enabled[4] == 1 and enabled[5] == 1
	var dispatch: bool = shape and before[0] == 0 and before[1] == 0 and before[2] == 0 and enabled[0] == 1 and enabled[1] == 1
	var timing: bool = shape and enabled[2] > 0 and enabled[3] == 1
	var frozen: bool = shape and disabled[0] == 2 and disabled[1] == 1 and disabled[2] == enabled[2] 		and disabled[6] == 1 and final_state == disabled
	var ok: bool = registered and active and payload and dispatch and timing and frozen and removed
	if not ok:
		failures += 1
		print("ENGINE_PROFILER_REFERENCE_DIAGNOSTIC before=", before, " enabled=", enabled,
			" disabled=", disabled, " final=", final_state)
	print("ENGINE_PROFILER_REFERENCE_ROUND round=", round, " registered=", registered, " active=", active,
		" payload=", payload, " dispatch=", dispatch, " timing=", timing, " frozen=", frozen, " removed=", removed)


func _state(profiler: EngineProfiler) -> Array:
	if not profiler.has_method("kotlin_snapshot"):
		return []
	var snapshot: Variant = profiler.call("kotlin_snapshot")
	return Array(snapshot) if snapshot is Array else []
