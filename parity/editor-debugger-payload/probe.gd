@tool
extends EditorPlugin

const ADDON := "debug_payload_author"
const GAME := "res://debug_payload_game.tscn"
const REPLY := "res://debug_payload_reply.txt"
const PLUGIN := &"debugsnap_plugin"
const VALID := &"debugsnap_valid"
const RETAINED := &"debugsnap_retained"
const UNEXPECTED := &"debugsnap_unexpected"
const EXPECTED := ["sample", "wrong_kind", "too_deep", "too_large", "check"]

class Observer extends EditorDebuggerPlugin:
	var messages: Array[String] = []

	func _has_capture(prefix: String) -> bool:
		return prefix == "debugsnap"

	func _capture(message: String, _data: Array, _session: int) -> bool:
		messages.append(message.get_slice(":", 1))
		return true

func _enter_tree() -> void:
	verify.call_deferred()

# Editor Run starts a new process. Make every child headless even without the author.
func _run_scene(_scene: String, args: PackedStringArray) -> PackedStringArray:
	return PackedStringArray(["--headless", "--audio-driver", "Dummy", "--disable-crash-handler"]) + args

func frames(count: int) -> void:
	for frame in count:
		await get_tree().process_frame

func launch(observer: Observer, expect_reply: bool) -> void:
	if FileAccess.file_exists(REPLY):
		DirAccess.remove_absolute(REPLY)
	observer.messages.clear()
	EditorInterface.play_custom_scene(GAME)
	for tick in 240:
		if observer.messages.size() >= EXPECTED.size() and (not expect_reply or FileAccess.file_exists(REPLY)):
			break
		await get_tree().process_frame
	if EditorInterface.is_playing_scene():
		EditorInterface.stop_playing_scene()
	await frames(12)

func verify() -> void:
	await frames(12)
	var observer := Observer.new()
	add_debugger_plugin(observer)
	# Warm the staged project's first Play before registering the author.
	await launch(observer, false)
	var failures := int(observer.messages != EXPECTED)
	for round_ in 2:
		for key in [PLUGIN, VALID, RETAINED, UNEXPECTED]:
			Engine.remove_meta(key)
		EditorInterface.set_plugin_enabled(ADDON, true)
		await frames(6)
		var id: int = Engine.get_meta(PLUGIN, 0)
		var registered := id != 0 and is_instance_id_valid(id)
		await launch(observer, true)
		var delivered := observer.messages == EXPECTED
		var accepted: bool = Engine.get_meta(VALID, false)
		var retained: bool = Engine.get_meta(RETAINED, false)
		var declined: bool = delivered and not Engine.get_meta(UNEXPECTED, false)
		var acknowledged := FileAccess.file_exists(REPLY) and FileAccess.get_file_as_string(REPLY) == "exact:99"

		EditorInterface.set_plugin_enabled(ADDON, false)
		await frames(6)
		var released := not is_instance_id_valid(id) and not EditorInterface.is_plugin_enabled(ADDON)
		Engine.remove_meta(VALID)
		Engine.remove_meta(RETAINED)
		await launch(observer, false)
		var inactive := observer.messages == EXPECTED and not FileAccess.file_exists(REPLY)
		inactive = inactive and not Engine.has_meta(VALID) and not Engine.has_meta(RETAINED)
		var ok: bool = registered and delivered and accepted and retained and declined and acknowledged and released and inactive
		print("CSHARP_EDITOR_DEBUGGER_PAYLOAD_ROUND round=", round_, " registered=", registered, " delivered=", delivered,
			" accepted=", accepted, " retained=", retained, " declined=", declined, " acknowledged=", acknowledged,
			" released=", released, " inactive=", inactive)
		failures += int(not ok)
	remove_debugger_plugin(observer)
	for key in [PLUGIN, VALID, RETAINED, UNEXPECTED]:
		Engine.remove_meta(key)
	print("CSHARP_EDITOR_DEBUGGER_PAYLOAD_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)
