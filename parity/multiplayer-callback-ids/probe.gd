extends SceneTree


class WideIds extends MultiplayerAPIExtension:
	var unique := 42
	var remote := 314

	func _get_unique_id() -> int:
		return unique

	func _get_remote_sender_id() -> int:
		return remote

	func kotlin_set_fixture_ids(next_unique: int, next_remote: int) -> void:
		unique = next_unique
		remote = next_remote


func _initialize() -> void:
	_probe.call_deferred()


func _probe() -> void:
	var user_args := OS.get_cmdline_user_args()
	var stock := "--stock" in user_args
	var csharp := "--csharp" in user_args
	var api: MultiplayerAPIExtension
	if stock:
		api = WideIds.new()
	else:
		var path := "res://scripts/MultiplayerCallbackIdsReference.cs" if csharp else "res://scripts/kotlin_multiplayer_api.kt"
		var script := load(path) as Script
		if script == null or not script.can_instantiate():
			print("MULTIPLAYER_CALLBACK_ID_RESULT unavailable")
			quit(1)
			return
		api = script.new() as MultiplayerAPIExtension
	var defaults := MultiplayerAPIExtension.new()
	var default_ids := Vector2i(defaults.get_unique_id(), defaults.get_remote_sender_id())
	var inputs := [[42, 314], [2147483647, -2147483648], [-2147483648, 2147483647]]
	var expected := inputs.duplicate()
	if not csharp:
		inputs.append_array([[4294967339, -4294966981], [-4294967253, 4294967611], [4294967339, 314], [42, 4294967611]])
		if stock:
			expected.append_array([[43, 315], [43, 315], [43, 314], [42, 315]])
		else:
			expected.append_array([[1, 0], [1, 0], [1, 314], [42, 0]])
	var failures := 0
	for index in inputs.size():
		api.call("kotlin_set_fixture_ids", inputs[index][0], inputs[index][1])
		# Keep integer endpoints as integers, without converting to Float32.
		var pair := [api.get_unique_id(), api.get_remote_sender_id()]
		print("MULTIPLAYER_CALLBACK_ID ", pair[0], ":", pair[1])
		if pair != expected[index]:
			failures += 1
	api = null
	defaults = null
	var passed := failures == 0 and default_ids == Vector2i(1, 0)
	print("MULTIPLAYER_CALLBACK_ID_RESULT defaults=", default_ids == Vector2i(1, 0), " failures=", failures)
	quit(0 if passed else 1)
