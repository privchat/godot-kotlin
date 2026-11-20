@tool
extends EditorPlugin

func _enter_tree() -> void:
	run.call_deferred()

func ledger() -> Dictionary:
	var probe := KotlinScript.new()
	var state: String = probe.probe_state()
	var values := {}
	for entry in state.split(" ", false):
		var key := entry.get_slice("=", 0)
		var value := entry.get_slice("=", 1).trim_suffix("]")
		if value.is_valid_int():
			values[key] = int(value)
	return values

func run() -> void:
	var before := ledger()
	for _round in 2:
		EditorInterface.set_plugin_enabled("customization", true)
		await get_tree().process_frame
		EditorInterface.set_plugin_enabled("customization", false)
		for _frame in 4:
			await get_tree().process_frame
	var after := ledger()
	var counts: bool = (
		after.instance_create - before.instance_create == 2
		and after.instance_free - before.instance_free == 2
	)
	var released := true
	for key in ["instances_alive", "owned_live", "conn_live", "cb_held_live", "script_refs_held"]:
		released = released and before.has(key) and after.has(key) and before[key] == after[key]
	print("EXPORT_CUSTOMIZATION_LIFECYCLE rounds=2 instances=", counts, " released=", released)
	get_tree().quit(0 if counts and released else 1)
