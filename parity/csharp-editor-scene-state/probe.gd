@tool
extends EditorPlugin

const ADDON := "editor_scene_state"
const EDITOR_NAME := "SceneStateParity"
const FIRST := "res://primary.tscn"
const SECOND := "res://secondary.tscn"
const EXTERNAL_SUFFIX := ".authoring.txt"
const PLUGIN_ID := &"scene_state_plugin_id"
const DRAFT_SCENE := &"scene_state_draft_scene"
const DRAFT_VALUE := &"scene_state_draft_value"
const RESTORED := &"scene_state_restored"
const EVENTS := &"scene_state_events"
const SAVED_PROPERTY := &"authored_revision"

func _enter_tree() -> void:
	_probe.call_deferred()

func _frames(count := 6) -> void:
	for frame in count:
		await get_tree().process_frame

func _scene(path: String, name_: String) -> bool:
	var file := FileAccess.open(path, FileAccess.WRITE)
	if file == null:
		return false
	file.store_string('[gd_scene format=3]\n\n[node name="%s" type="Node"]\n' % name_)
	file.close()
	return true

func _state_file(scene_path: String) -> String:
	return EditorInterface.get_editor_paths().get_project_settings_dir().path_join(
		"%s-editstate-%s.cfg" % [scene_path.get_file(), scene_path.md5_text()])

func _state_saved(scene_path: String, revision: String) -> bool:
	var config := ConfigFile.new()
	if config.load(_state_file(scene_path)) != OK:
		return false
	var state: Variant = config.get_value("editor_states", EDITOR_NAME, null)
	return state is Dictionary and state == {"revision": revision}

func _no_state_saved(scene_path: String) -> bool:
	var config := ConfigFile.new()
	return config.load(_state_file(scene_path)) == OK and not config.has_section_key("editor_states", EDITOR_NAME)

func _saved_scene(path: String, expected: String) -> bool:
	var packed := ResourceLoader.load(path, "PackedScene", ResourceLoader.CACHE_MODE_IGNORE) as PackedScene
	if packed == null:
		return false
	var root := packed.instantiate()
	var observed: Variant = root.get_meta(SAVED_PROPERTY, "") if root.has_meta(SAVED_PROPERTY) else ""
	root.free()
	return observed == expected

func _stage(scene_path: String, revision: String) -> void:
	Engine.set_meta(DRAFT_SCENE, scene_path)
	Engine.set_meta(DRAFT_VALUE, revision)

func _has_event(event: String) -> bool:
	return str(Engine.get_meta(EVENTS, "")).split(";").has(event)

func _sidecar_has_revision(path: String, revision: String) -> bool:
	var sidecar := path + EXTERNAL_SUFFIX
	return FileAccess.file_exists(sidecar) and FileAccess.get_file_as_string(sidecar) == revision

func _probe() -> void:
	await _frames(12)
	if not _scene(FIRST, "Primary") or not _scene(SECOND, "Secondary"):
		_finish(false)
		return
	var all_passed := true
	for round in 2:
		Engine.set_meta(EVENTS, "")
		Engine.set_meta(RESTORED, "")
		EditorInterface.set_plugin_enabled(ADDON, true)
		await _frames()
		var id := int(Engine.get_meta(PLUGIN_ID, 0))
		var registered := id != 0 and is_instance_id_valid(id) and EditorInterface.is_plugin_enabled(ADDON)
		registered = registered and _has_event("enter") and _has_event("enable")
		var revision := "revision-%d" % (round + 1)
		EditorInterface.open_scene_from_path(FIRST)
		await _frames()
		var external_path := FIRST + EXTERNAL_SUFFIX
		if FileAccess.file_exists(external_path) and DirAccess.remove_absolute(external_path) != OK:
			_finish(false)
			return
		if DirAccess.make_dir_absolute(external_path) != OK:
			_finish(false)
			return
		_stage(FIRST, revision)
		var applied := EditorInterface.save_scene() == OK and _has_event("apply:" + revision) and _saved_scene(FIRST, revision)
		var recorded := _state_saved(FIRST, revision) and _has_event("capture:" + revision)
		print("EDITOR_SCENE_STATE_ARTIFACT round=", round, " scene_sha256=", FileAccess.get_sha256(FIRST),
			" state_sha256=", FileAccess.get_sha256(_state_file(FIRST)))
		var failed_write := (not FileAccess.file_exists(external_path) and DirAccess.dir_exists_absolute(external_path)
			and _has_event("external-open-failed:" + revision) and not _has_event("external-saved:" + revision))
		var reported := FIRST in EditorInterface.get_unsaved_scenes() and _has_event("external-unsaved:" + revision)
		var recovered := (DirAccess.remove_absolute(external_path) == OK and EditorInterface.save_scene() == OK
			and _has_event("external-saved:" + revision) and _sidecar_has_revision(FIRST, revision)
			and FIRST not in EditorInterface.get_unsaved_scenes())
		var before_repeat := str(Engine.get_meta(EVENTS, "")).split(";").count("external-saved:" + revision)
		var repeated := (EditorInterface.save_scene() == OK and _sidecar_has_revision(FIRST, revision)
			and before_repeat == 1
			and str(Engine.get_meta(EVENTS, "")).split(";").count("external-saved:" + revision) == before_repeat)
		print("EDITOR_EXTERNAL_DATA_ARTIFACT round=", round, " sha256=", FileAccess.get_sha256(external_path))
		var closed := EditorInterface.close_scene() == OK
		await _frames()
		EditorInterface.open_scene_from_path(SECOND)
		await _frames()
		_stage(FIRST, "unrelated")
		var refused := (EditorInterface.save_scene() == OK and not _has_event("apply:unrelated")
			and _saved_scene(SECOND, "") and _no_state_saved(SECOND))
		Engine.set_meta(RESTORED, "")
		EditorInterface.open_scene_from_path(FIRST)
		await _frames()
		var restored: bool = closed and Engine.get_meta(RESTORED, "") == revision and _has_event("restore:" + revision)

		Engine.set_meta(EVENTS, "")
		EditorInterface.set_plugin_enabled(ADDON, false)
		await _frames()
		var released := not EditorInterface.is_plugin_enabled(ADDON) and not is_instance_id_valid(id)
		released = released and str(Engine.get_meta(EVENTS, "")) == "clear;disable;exit;"
		var sidecar_scoped := not FileAccess.file_exists(SECOND + EXTERNAL_SUFFIX)
		var after := str(Engine.get_meta(EVENTS, ""))
		_stage(FIRST, "disabled")
		var inactive: bool = EditorInterface.save_scene() == OK and _saved_scene(FIRST, revision) and Engine.get_meta(EVENTS, "") == after
		EditorInterface.close_scene()
		await _frames()
		if SECOND in EditorInterface.get_open_scenes():
			EditorInterface.open_scene_from_path(SECOND)
			await _frames()
			EditorInterface.close_scene()
			await _frames()
		print("CSHARP_EDITOR_SCENE_STATE_ROUND round=", round, " registered=", registered, " applied=", applied,
			" recorded=", recorded, " refused=", refused, " restored=", restored, " released=", released, " inactive=", inactive)
		var sidecar_inactive := inactive and _sidecar_has_revision(FIRST, revision)
		print("CSHARP_EDITOR_EXTERNAL_DATA_ROUND round=", round, " failed_write=", failed_write, " reported=", reported,
			" recovered=", recovered, " repeated=", repeated, " scoped=", sidecar_scoped, " inactive=", sidecar_inactive)
		all_passed = (registered and applied and recorded and refused and restored and released and inactive
			and failed_write and reported and recovered and repeated and sidecar_scoped and sidecar_inactive and all_passed)
	for key in [PLUGIN_ID, DRAFT_SCENE, DRAFT_VALUE, RESTORED, EVENTS]:
		Engine.remove_meta(key)
	_finish(all_passed)

func _finish(passed: bool) -> void:
	print("CSHARP_EDITOR_SCENE_STATE_RESULT failures=", 0 if passed else 1)
	get_tree().quit(0 if passed else 1)
