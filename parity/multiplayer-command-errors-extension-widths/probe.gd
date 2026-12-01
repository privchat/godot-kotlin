extends SceneTree

const WRAP := 4294967296


func _initialize() -> void:
	_probe.call_deferred()


func _observe(api: MultiplayerAPIExtension, target: Node, reply: int) -> Array:
	api.call("configure_command_reply", reply, target.get_instance_id())
	var results := [
		api.poll(),
		api.rpc(7, target, &"receive", [1 << 41, null]),
		api.object_configuration_add(target, "网络"),
		api.object_configuration_remove(target, null),
	]
	return [results, api.call("command_calls")]


func _probe() -> void:
	var script := load("res://scripts/kotlin_multiplayer_command_errors.kt") as Script
	var api := script.new() as MultiplayerAPIExtension if script and script.can_instantiate() else null
	if api == null:
		print("MULTIPLAYER_COMMAND_ENUM_RESULT unavailable")
		quit(1)
		return
	var target := Node.new()
	var csharp := "--csharp" in OS.get_cmdline_user_args()
	var stock := _observe(api, target, OK) == [[OK, OK, OK, OK], 15]
	var exact := true
	for value: int in [ERR_UNAVAILABLE, ERR_BUSY, ERR_PRINTER_ON_FIRE]:
		exact = _observe(api, target, value) == [[value, value, value, value], 15] and exact

	var refusals: Array[bool] = []
	if not csharp:
		for invalid: int in [WRAP, -WRAP, WRAP + ERR_BUSY, -1, ERR_PRINTER_ON_FIRE + 1]:
			var observed := _observe(api, target, invalid)
			for value: int in observed[0]:
				refusals.append(value == FAILED and observed[1] == 15)
			if observed != [[FAILED, FAILED, FAILED, FAILED], 15]:
				print("MULTIPLAYER_COMMAND_ENUM_MISMATCH proposed=", invalid, " observed=", observed)

	var recovered := _observe(api, target, OK) == [[OK, OK, OK, OK], 15]
	var refused: bool = api.rpc(8, target, &"receive", [1 << 41, null]) == ERR_INVALID_DATA and api.call("command_calls") == 15
	var witness: WeakRef = weakref(api)
	if csharp:
		api.call("release_command_wrapper")
	api = null
	target.free()
	await process_frame
	var released: bool = witness.get_ref() == null
	print("MULTIPLAYER_COMMAND_ENUM_SHARED stock=", stock, " exact=", exact, " recovered=", recovered,
		" refused=", refused, " released=", released)
	print("MULTIPLAYER_COMMAND_ENUM_REFUSALS ", "typed" if csharp else str(refusals))
	var passed := stock and exact and recovered and refused and released and (csharp or refusals.count(true) == 20)
	print("MULTIPLAYER_COMMAND_ENUM_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
