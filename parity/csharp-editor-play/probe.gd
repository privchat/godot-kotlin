@tool
extends EditorPlugin

const ADDON := "editor_play_parity"
const SCENE := "res://editor_play_game.tscn"
const RECORD := "res://editor_play_record.txt"
const EVENTS := &"editor_play_events"
const MODE := &"editor_play_mode"
const PLUGIN_ID := &"editor_play_plugin_id"

class SessionObserver extends EditorDebuggerPlugin:
	var breaks := 0
	var can_debug := false

	func _setup_session(session_id: int) -> void:
		get_session(session_id).breaked.connect(_on_break)

	func _on_break(debuggable: bool) -> void:
		breaks += 1
		can_debug = debuggable

func _enter_tree() -> void:
	_probe.call_deferred()

# EditorRun does not forward the editor's --headless. Keep this addon active
# for every Play, including the post-removal control, so no child opens a window.
func _run_scene(_scene: String, args: PackedStringArray) -> PackedStringArray:
	return PackedStringArray(["--headless", "--audio-driver", "Dummy"]) + args

func _frames(count := 6) -> void:
	for frame in count:
		await get_tree().process_frame

func _events() -> String:
	return str(Engine.get_meta(EVENTS, ""))

func _reset_record() -> void:
	if FileAccess.file_exists(RECORD):
		DirAccess.remove_absolute(RECORD)

func _wait_for_record(observer: SessionObserver, should_break: bool) -> void:
	for frame in 240:
		if FileAccess.file_exists(RECORD) and (not should_break or observer.breaks > 0):
			return
		await get_tree().process_frame

func _stop() -> void:
	if EditorInterface.is_playing_scene():
		EditorInterface.stop_playing_scene()
	await _frames(12)

func _probe() -> void:
	await _frames(12)
	var observer := SessionObserver.new()
	add_debugger_plugin(observer)
	var all_passed := true
	for round in 2:
		Engine.set_meta(EVENTS, "")
		Engine.set_meta(MODE, "block")
		EditorInterface.set_plugin_enabled(ADDON, true)
		await _frames()
		var id := int(Engine.get_meta(PLUGIN_ID, 0))
		var registered := id != 0 and is_instance_id_valid(id) and EditorInterface.is_plugin_enabled(ADDON)
		registered = registered and _events() == "enter;enable;"
		_reset_record()
		observer.breaks = 0
		EditorInterface.play_custom_scene(SCENE)
		await _frames(20)
		var blocked := (_events() == "enter;enable;build:block;" and not EditorInterface.is_playing_scene()
			and not FileAccess.file_exists(RECORD) and observer.breaks == 0)
		Engine.set_meta(MODE, "run")
		Engine.set_meta(EVENTS, "")
		EditorInterface.play_custom_scene(SCENE)
		await _wait_for_record(observer, true)
		var launched := FileAccess.file_exists(RECORD) and FileAccess.get_file_as_string(RECORD) == "headless|%s|from-editor-plugin" % SCENE
		var called := _events() == "build:run;args:true;breakpoints;"
		var paused := observer.breaks == 1 and observer.can_debug
		if launched:
			print("EDITOR_PLAY_ARTIFACT round=", round, " sha256=", FileAccess.get_sha256(RECORD))
		await _stop()

		Engine.set_meta(EVENTS, "")
		EditorInterface.set_plugin_enabled(ADDON, false)
		await _frames()
		var released := (not EditorInterface.is_plugin_enabled(ADDON) and not is_instance_id_valid(id)
			and _events() == "disable;exit;")
		observer.breaks = 0
		_reset_record()
		EditorInterface.play_custom_scene(SCENE)
		await _wait_for_record(observer, false)
		await _frames(12)
		var inactive := (FileAccess.file_exists(RECORD) and FileAccess.get_file_as_string(RECORD) == "headless|%s|" % SCENE
			and observer.breaks == 0 and _events() == "disable;exit;")
		await _stop()

		print("CSHARP_EDITOR_PLAY_ROUND round=", round, " registered=", registered, " blocked=", blocked,
			" launched=", launched, " called=", called, " paused=", paused, " released=", released, " inactive=", inactive)
		all_passed = registered and blocked and launched and called and paused and released and inactive and all_passed
	_reset_record()
	remove_debugger_plugin(observer)
	observer = null
	Engine.remove_meta(EVENTS)
	Engine.remove_meta(MODE)
	Engine.remove_meta(PLUGIN_ID)
	print("CSHARP_EDITOR_PLAY_RESULT failures=", 0 if all_passed else 1)
	get_tree().quit(0 if all_passed else 1)
