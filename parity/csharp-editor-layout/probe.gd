@tool
extends EditorPlugin

const ADDON := "editor_layout_parity"
const SECTION := "GodotKotlinLayoutParity"
const FOREIGN := "UnrelatedLayoutParity"
const POSITION := Vector2i(-12, 27)
const PLUGIN_ID := &"layout_plugin_id"
const DRAFT := &"layout_draft"
const CAPTURED := &"layout_captured"
const RESTORED := &"layout_restored"
const POSITION_KEY := &"layout_position"
const REJECTED := &"layout_rejected"

func _enter_tree() -> void:
	_probe.call_deferred()

func _frames(count: int) -> void:
	for frame in count:
		await get_tree().process_frame

func _layout_path() -> String:
	return EditorInterface.get_editor_paths().get_project_settings_dir().path_join("editor_layout.cfg")

func _read_layout() -> ConfigFile:
	var config := ConfigFile.new()
	config.load(_layout_path())
	return config

func _saved(revision: String) -> bool:
	var config := _read_layout()
	return (config.get_value(SECTION, "revision", "") == revision
		and config.get_value(SECTION, "position", Vector2i.ZERO) == POSITION
		and config.get_value(FOREIGN, "sentinel", "") == "preserve-me")

func _queue_and_wait(plugin: EditorPlugin, revision: String) -> bool:
	Engine.set_meta(DRAFT, revision)
	plugin.queue_save_layout()
	for attempt in 180:
		if Engine.get_meta(CAPTURED, "") == revision and _saved(revision):
			return true
		await get_tree().process_frame
	return false

func _probe() -> void:
	await _frames(30)
	var id := int(Engine.get_meta(PLUGIN_ID, 0))
	var plugin := instance_from_id(id) as EditorPlugin if is_instance_id_valid(id) else null
	var registered := is_instance_valid(plugin) and EditorInterface.is_plugin_enabled(ADDON)
	var phase := OS.get_environment("GODOT_KOTLIN_LAYOUT_PHASE")

	if not registered:
		_finish(phase, false)
		return
	if phase == "save":
		var config := _read_layout()
		var empty: bool = not config.has_section(SECTION) and Engine.get_meta(RESTORED, "") == ""
		config.set_value(FOREIGN, "sentinel", "preserve-me")
		var seeded := config.save(_layout_path()) == OK
		var first := await _queue_and_wait(plugin, "layout-v1")
		var second := await _queue_and_wait(plugin, "layout-v2")
		print("CSHARP_EDITOR_LAYOUT_SAVE empty=", empty, " seeded=", seeded, " first=", first, " second=", second)
		_finish(phase, empty and seeded and first and second)
	elif phase == "restore":
		var restored: bool = (Engine.get_meta(RESTORED, "") == "layout-v2"
			and Engine.get_meta(POSITION_KEY, Vector2i.ZERO) == POSITION
			and _saved("layout-v2"))
		EditorInterface.set_plugin_enabled(ADDON, false)
		var released := not is_instance_id_valid(id) and not EditorInterface.is_plugin_enabled(ADDON)
		Engine.set_meta(DRAFT, "disabled-draft")
		queue_save_layout()
		await _frames(65)
		var inactive: bool = _saved("layout-v2") and Engine.get_meta(CAPTURED, "") == ""
		var config := _read_layout()
		config.set_value(SECTION, "position", "wrong-type")
		var malformed := config.save(_layout_path()) == OK
		print("CSHARP_EDITOR_LAYOUT_RESTORE restored=", restored, " released=", released,
			" inactive=", inactive, " malformed=", malformed)
		_finish(phase, restored and released and inactive and malformed)
	elif phase == "reject":
		var config := _read_layout()
		var rejected: bool = Engine.get_meta(REJECTED, false) and Engine.get_meta(RESTORED, "") == ""
		var unchanged: bool = (config.get_value(SECTION, "position", "") == "wrong-type"
			and config.get_value(FOREIGN, "sentinel", "") == "preserve-me")
		config.erase_section_key(SECTION, "position")
		var prepared := config.save(_layout_path()) == OK
		print("CSHARP_EDITOR_LAYOUT_REJECT rejected=", rejected, " unchanged=", unchanged, " prepared_missing=", prepared)
		_finish(phase, rejected and unchanged and prepared)
	elif phase == "missing":
		var config := _read_layout()
		var rejected: bool = Engine.get_meta(REJECTED, false) and Engine.get_meta(RESTORED, "") == ""
		var scoped: bool = (not config.has_section_key(SECTION, "position")
			and config.get_value(SECTION, "revision", "") == "layout-v2"
			and config.get_value(FOREIGN, "sentinel", "") == "preserve-me")
		print("CSHARP_EDITOR_LAYOUT_MISSING rejected=", rejected, " scoped=", scoped)
		_finish(phase, rejected and scoped)
	else:
		_finish(phase, false)

func _finish(phase: String, passed: bool) -> void:
	for key in [PLUGIN_ID, DRAFT, CAPTURED, RESTORED, POSITION_KEY, REJECTED]:
		if Engine.has_meta(key):
			Engine.remove_meta(key)
	print("CSHARP_EDITOR_LAYOUT_RESULT phase=", phase, " failures=", 0 if passed else 1)
	get_tree().quit(0 if passed else 1)
