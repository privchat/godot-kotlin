extends SceneTree

func _initialize() -> void:
	_probe.call_deferred()

func _payload() -> Dictionary:
	return {"name": "雪🎮", "bytes": PackedByteArray([0, 255, 128]),
		"values": [PackedInt32Array([-2147483648, 2147483647]), null, true, 1 << 41, 1.5]}

func _probe() -> void:
	var script := load("res://scripts/kotlin_rpc_payload_api.kt") as Script
	var api := script.new() as MultiplayerAPIExtension if script and script.can_instantiate() else null
	if api == null:
		print("RPC_PAYLOAD_RESULT failures=1")
		quit(1)
		return
	var branch := Node.new()
	branch.name = "RpcPayloadBranch"
	root.add_child(branch)
	var path := branch.get_path()
	var original := branch.get_multiplayer()
	set_multiplayer(api, path)
	var installed: bool = branch.get_multiplayer() == api and api.call("kotlin_installations") == 1
	var input := _payload()
	var direct := api.rpc(7, branch, &"receive", [input]) == OK
	var through_node := branch.rpc_id(7, &"receive", input) == OK
	var deliveries: bool = api.call("kotlin_deliveries") == 2
	input.bytes = PackedByteArray()
	input.values[0] = PackedInt32Array()
	input.values[4] = 500.0
	var copied: bool = api.call("kotlin_snapshot_matches") == true

	var invalid := [
		{"name": "雪🎮", "bytes": PackedByteArray([0, 255, 128]), "values": [Resource.new(), null, true, 1 << 41, 1.5]},
		{"name": "雪🎮", "bytes": PackedByteArray([0, 255, 128]), "values": [PackedInt32Array(), null, true, 1 << 41, NAN]},
		{1: "numeric key"},
	]
	var too_large := PackedByteArray()
	too_large.resize(65537)
	invalid.append({"name": "雪🎮", "bytes": too_large, "values": [PackedInt32Array(), null, true, 1 << 41, 1.5]})
	var deep: Variant = "axis"
	for _step in range(9):
		deep = [deep]
	invalid.append({"values": deep})
	var refused := true
	for payload: Dictionary in invalid:
		refused = api.rpc(7, branch, &"receive", [payload]) == ERR_INVALID_DATA and refused
	refused = refused and api.rpc(8, branch, &"receive", [_payload()]) == ERR_INVALID_PARAMETER \
		and api.call("kotlin_deliveries") == 2 and api.call("kotlin_snapshot_matches") == true

	set_multiplayer(null, path)
	var restored: bool = branch.get_multiplayer() == original and api.call("kotlin_installations") == 0
	var branch_life: WeakRef = weakref(branch)
	branch.free()
	var no_retained_target: bool = branch_life.get_ref() == null and api.call("kotlin_snapshot_matches") == true
	var id := api.get_instance_id()
	if api.has_method("ReleaseManagedReference"):
		api.call("ReleaseManagedReference")
	api = null
	await process_frame
	var released := not is_instance_id_valid(id)
	print("RPC_PAYLOAD_SHARED installed=", installed, " direct=", direct, " node=", through_node,
		" deliveries=", deliveries, " copied=", copied, " refused=", refused, " restored=", restored,
		" no_target=", no_retained_target, " released=", released)
	var passed := installed and direct and through_node and deliveries and copied and refused and restored and no_retained_target and released
	print("RPC_PAYLOAD_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
