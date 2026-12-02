@tool
extends EditorPlugin

const PREFIX = "CSHARP_INSPECTOR_UNDO_REDO_HOOK_"
const ADDON = "inspector_undo_hook_subject"
const PATH = "res://undo_hook_target.tscn"
const OFFSET = &"offset"
const META_OWNER = &"r151_hook_owner"
const META_TARGET = &"r151_hook_target"
const META_CLOSED = &"r151_hook_closed"
const TINT = Color(0.25, 0.5, 0.75, 1)


func _enter_tree() -> void:
	_run.call_deferred()


func _frames(count: int) -> void:
	for frame in count:
		await get_tree().process_frame


func _state(sprite: Sprite2D, offset: Vector2, position: Vector2, tint: Color) -> bool:
	return sprite.offset == offset and sprite.position == position and sprite.modulate == tint


func _run() -> void:
	await _frames(12)
	EditorInterface.open_scene_from_path(PATH)
	await _frames(8)
	var target := EditorInterface.get_edited_scene_root() as Sprite2D
	if target == null:
		_end("loaded=false")
		return
	Engine.set_meta(META_TARGET, target.get_instance_id())
	EditorInterface.set_plugin_enabled(ADDON, true)
	await _frames(5)
	var id: int = Engine.get_meta(META_OWNER, 0)
	var hook := instance_from_id(id) if id else null
	EditorInterface.inspect_object(target, "", true)
	await _frames(8)
	var row: EditorProperty
	for candidate in EditorInterface.get_inspector().find_children("*", "EditorProperty", true, false):
		if candidate.get_edited_property() == OFFSET:
			row = candidate
			break
	if hook == null or row == null:
		EditorInterface.set_plugin_enabled(ADDON, false)
		_end("registered=false")
		return

	var manager := get_undo_redo()
	var history_id := manager.get_object_history_id(target)
	var history := manager.get_history_undo_redo(history_id)
	manager.clear_history(history_id)
	row.emit_changed(OFFSET, Vector2(2.5, 3.5))
	var staged: bool = hook.call("staged_count") == 1 and _state(target, Vector2(2.5, 3.5), Vector2(10, 14), TINT)
	var single := history.get_history_count() == 1
	var guarded: bool = hook.call("guarded_close") and hook.call("expired_draft")
	var undo := history.has_undo() and history.undo() and _state(target, Vector2.ZERO, Vector2(1, 2), Color.WHITE)
	var redo := history.has_redo() and history.redo() and _state(target, Vector2(2.5, 3.5), Vector2(10, 14), TINT)

	manager.clear_history(history_id)
	hook.call("allow_poison", true)
	var prior_position := target.position
	var prior_tint := target.modulate
	row.emit_changed(OFFSET, Vector2(3, 4))
	var refused: bool = hook.call("rejected_count") == 1 and history.get_history_count() == 1 \
		and _state(target, Vector2(3, 4), prior_position, prior_tint)
	var refused_undo := history.undo() and _state(target, Vector2(2.5, 3.5), prior_position, prior_tint)
	var refused_redo := history.redo() and _state(target, Vector2(3, 4), prior_position, prior_tint)

	EditorInterface.set_plugin_enabled(ADDON, false)
	hook = null
	await _frames(8)
	var removed: bool = not is_instance_id_valid(id) and Engine.get_meta(META_CLOSED, false) \
		and not EditorInterface.is_plugin_enabled(ADDON)
	manager.clear_history(history_id)
	row.emit_changed(OFFSET, Vector2(5, 6))
	var inactive := _state(target, Vector2(5, 6), prior_position, prior_tint)

	EditorInterface.save_scene_as(PATH, false)
	var packed := ResourceLoader.load(PATH, "PackedScene", ResourceLoader.CACHE_MODE_IGNORE) as PackedScene
	var copy := packed.instantiate() as Sprite2D if packed != null else null
	var persisted := copy != null and _state(copy, Vector2(5, 6), prior_position, prior_tint)
	if copy != null:
		copy.free()
	EditorInterface.inspect_object(null, "", true)
	_end("staged=%s single=%s guarded=%s undo=%s redo=%s refused=%s refused_undo=%s refused_redo=%s removed=%s inactive=%s persisted=%s" % [
		staged, single, guarded, undo, redo, refused, refused_undo, refused_redo, removed, inactive, persisted,
	])


func _end(outcome: String) -> void:
	var failures := int("false" in outcome)
	print(PREFIX + "SCENE " + outcome)
	print(PREFIX + "RESULT failures=%d" % failures)
	for key in [META_TARGET, META_OWNER, META_CLOSED]:
		Engine.remove_meta(key)
	get_tree().quit(failures)
