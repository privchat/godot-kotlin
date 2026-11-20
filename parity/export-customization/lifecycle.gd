@tool
extends EditorPlugin

func _enter_tree() -> void:
	run.call_deferred()

func ledger() -> Dictionary:
	if not ClassDB.class_exists("KotlinScript"):
		return {}
	var state: String = load("res://addons/driver/kotlin_ledger.gd").counters()
	var values := {}
	for entry in state.split(" ", false):
		var key := entry.get_slice("=", 0)
		var value := entry.get_slice("=", 1).trim_suffix("]")
		if value.is_valid_int():
			values[key] = int(value)
	return values

func run() -> void:
	var before := ledger()
	var managed := not ClassDB.class_exists("KotlinScript")
	var collector: Node
	if managed:
		collector = Node.new()
		collector.set_script(load("res://scripts/BuildProfileLifetime.cs"))
	var seen: Array[int] = []
	var released := true
	for _round in 2:
		EditorInterface.set_plugin_enabled("customization", true)
		await get_tree().process_frame
		var instance_id := int(get_tree().get_meta(&"customization_exporter_id", 0))
		released = released and instance_id != 0 and not seen.has(instance_id)
		seen.append(instance_id)
		EditorInterface.set_plugin_enabled("customization", false)
		for _frame in 4:
			await get_tree().process_frame
		if managed:
			for _collection in 3:
				collector.call("CollectWrappers")
				await get_tree().process_frame
		released = released and not is_instance_id_valid(instance_id)
	var after := ledger()
	var counts := seen.size() == 2
	if not managed:
		counts = counts and int(after.get("instance_create", -1)) - int(before.get("instance_create", -1)) == 2 \
			and int(after.get("instance_free", -1)) - int(before.get("instance_free", -1)) == 2
		for key in ["instances_alive", "owned_live", "conn_live", "cb_held_live", "script_refs_held"]:
			released = released and before.has(key) and after.has(key) and before[key] == after[key]
	else:
		collector.free()
	print("EXPORT_CUSTOMIZATION_LIFECYCLE rounds=2 instances=", counts, " released=", released)
	get_tree().quit(0 if counts and released else 1)
