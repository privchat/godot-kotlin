extends RefCounted

# The runner names the scene to execute through one of two channels. Environment works wherever the harness can
# start the process (desktop product, iOS simulator via SIMCTL_CHILD_*). It cannot work in an exported Android
# APK: `OS.get_environment` is POSIX getenv there, and neither `am start` nor the packaged app's own process can
# set it — so Android carries the name in the engine command line instead (`command_line/extra_args` in the
# preset becomes `assets/_cl_`, platform/android/export/export_plugin.cpp:3001-3075, which GodotActivity reads
# back at startup). Both channels are recorded in the log so a product run proves which one answered.
static func requested() -> String:
	var from_env := OS.get_environment("GODOT_KOTLIN_PROBE")
	if from_env != "":
		print("PROBE_REQUEST channel=env scene=", from_env)
		return from_env
	for argument in OS.get_cmdline_user_args():
		if argument.begins_with("--probe="):
			var from_arg := argument.substr("--probe=".length())
			print("PROBE_REQUEST channel=argv scene=", from_arg)
			return from_arg
	return ""

# All assertions are shared. On iOS, explicitly close the scene before collecting the final ledger:
# SceneTree.quit does not terminate UIKit and simctl termination is not an engine cleanup assertion.
static func finish(tree: SceneTree, scene: String, failures: int) -> void:
	if requested() != scene:
		tree.quit(1 if failures > 0 else 0)
		return
	# Let the original _ready/_finish frames unwind so their local Callables and Resources are gone.
	await tree.process_frame
	if tree.current_scene != null:
		tree.current_scene.free()
	for frame in range(8):
		await tree.process_frame
	var probe = KotlinScript.new()
	var tail: String = probe.probe_state()
	var cleanup := {}
	for key in ["instances_alive", "script_refs_held", "pending_release", "owned_live", "conn_live", "conn_handout_live", "cb_held_live"]:
		cleanup[key] = _field(tail, key + "=")
		if cleanup[key] != 0:
			failures += 1
			print("PROBE_CLEANUP_FAIL ", scene, " ", key, "=", cleanup[key])
	var balanced := _field(tail, "conn_created=") == _field(tail, "conn_engine_freed=")
	if not balanced:
		failures += 1
	print("PROBE_CLEANUP scene=", scene, " failures=", failures)
	var output := FileAccess.open("user://probe-result.json", FileAccess.WRITE)
	if output == null:
		push_error("Could not write probe result")
	else:
		output.store_string(JSON.stringify({"scene": scene, "failures": failures, "platform": OS.get_name(), "arm64": OS.has_feature("arm64"), "cleanup": cleanup, "callables_balanced": balanced}))
		output.close()
	tree.quit(1 if failures > 0 else 0)

static func _field(text: String, key: String) -> int:
	var start := text.find(key)
	return -1 if start < 0 else int(text.substr(start + key.length()).split(" ")[0])
