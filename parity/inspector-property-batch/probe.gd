@tool
extends EditorPlugin

const PREFIX = "CSHARP_INSPECTOR_PROPERTY_BATCH_"
const PATH = "res://batch_target.tscn"


func _enter_tree() -> void:
	_run.call_deferred()


func _frames(count: int) -> void:
	for frame in count:
		await get_tree().process_frame


func _matches(target: Sprite2D, edited: bool, reloaded: bool = false) -> bool:
	# beta3's scene text writer rounds the large Float64 when saving either language's value.
	var wide_sample := 9.007199e15 if reloaded else 9007199254740992.0
	if edited:
		return target.position == Vector2(1.25, -3.5) and target.modulate == Color(0.25, 0.5, 0.75, 1) \
			and target.get("labels") == PackedStringArray(["second", "", "完"]) and target.get("revision") == 9007199254740994 \
			and target.get("samples") == PackedInt64Array([-9223372036854775807 - 1, 9007199254740995, 9223372036854775807]) \
			and target.get("bytes") == PackedByteArray([0, 255]) \
			and target.get("integers") == PackedInt32Array([-2147483648, 2147483647]) \
			and target.get("floats") == PackedFloat32Array([0.125, 16777216.0]) \
			and target.get("doubles") == PackedFloat64Array([-0.125, wide_sample]) \
			and target.get("points") == PackedVector2Array([Vector2(-3.25, 0.5)]) \
			and target.get("authored_text") == "编辑\uFEFF🙂" and target.get("authored_name") == &"帧名" \
			and target.get("authored_path") == ^"Root/入口:属性"
	return target.position == Vector2(1, 2) and target.modulate == Color(0.125, 0.25, 0.5, 1) \
		and target.get("labels") == PackedStringArray(["first"]) and target.get("revision") == 9007199254740993 \
		and target.get("samples") == PackedInt64Array([9007199254740993]) \
		and target.get("bytes") == PackedByteArray([5]) and target.get("integers") == PackedInt32Array([6]) \
		and target.get("floats") == PackedFloat32Array([0.25]) and target.get("doubles") == PackedFloat64Array([0.5]) \
		and target.get("points") == PackedVector2Array([Vector2(1, 1)]) \
		and target.get("authored_text") == "before" and target.get("authored_name") == &"before" \
		and target.get("authored_path") == ^"Root/Before"


func _external_actions(plugin: EditorInspectorPlugin, target: Sprite2D, manager: EditorUndoRedoManager, scene_id: int) -> Array[bool]:
	var scene_history := manager.get_history_undo_redo(scene_id)
	var global_id := manager.get_object_history_id(manager)
	var global_history := manager.get_history_undo_redo(global_id)

	manager.create_action("Caller scene action", UndoRedo.MERGE_DISABLE, target)
	manager.add_do_property(target, &"visible", false)
	manager.add_undo_property(target, &"visible", true)
	var scene_refused: bool = not manager.is_committing_action() and not plugin.call("submit", "valid") \
		and target.visible and _matches(target, false)
	manager.commit_action()
	var scene_preserved := scene_history.get_history_count() == 1 and scene_history.get_current_action_name() == "Caller scene action" \
		and not target.visible and _matches(target, false)
	scene_history.undo()
	scene_preserved = scene_preserved and target.visible and _matches(target, false)
	manager.clear_history(scene_id)

	var unrelated := RefCounted.new()
	unrelated.set_meta(&"sample", 1)
	manager.create_action("Caller global action", UndoRedo.MERGE_DISABLE, unrelated)
	manager.add_do_method(unrelated, &"set_meta", &"sample", 2)
	manager.add_undo_method(unrelated, &"set_meta", &"sample", 1)
	var global_refused: bool = not manager.is_committing_action() and not plugin.call("submit", "valid") \
		and unrelated.get_meta(&"sample") == 1 and _matches(target, false)
	manager.commit_action()
	var global_preserved: bool = global_history.get_history_count() == 1 and global_history.get_current_action_name() == "Caller global action" \
		and unrelated.get_meta(&"sample") == 2 and _matches(target, false)
	var redo_preserved: bool = global_history.undo() and global_history.has_redo() and unrelated.get_meta(&"sample") == 1 \
		and not plugin.call("submit", "valid") and global_history.has_redo() \
		and unrelated.get_meta(&"sample") == 1 and _matches(target, false)
	redo_preserved = redo_preserved and global_history.redo() and unrelated.get_meta(&"sample") == 2
	manager.clear_history(global_id)

	var global_count := global_history.get_history_count()
	manager.create_action("Unassigned operation-free draft")
	var unassigned_unobservable := not manager.is_committing_action() \
		and manager.get_object_history_id(manager) == global_id and global_history.get_history_count() == global_count \
		and not global_history.has_redo()
	manager.commit_action()
	return [scene_refused and scene_preserved, global_refused and global_preserved, redo_preserved, unassigned_unobservable]


func _run() -> void:
	await _frames(12)
	var script := load("@SCRIPT@") as Script
	if script == null or not script.is_tool():
		print(PREFIX + "RESULT failures=1 context=false")
		get_tree().quit(1)
		return
	var plugin := EditorInspectorPlugin.new()
	plugin.set_script(script)
	var plugin_id := plugin.get_instance_id()
	add_inspector_plugin(plugin)
	EditorInterface.open_scene_from_path(PATH)
	await _frames(8)
	var target := EditorInterface.get_edited_scene_root() as Sprite2D
	if target == null:
		remove_inspector_plugin(plugin)
		print(PREFIX + "RESULT failures=1 scene=false")
		get_tree().quit(1)
		return
	EditorInterface.inspect_object(target, "", true)
	await _frames(8)
	var inspector := EditorInterface.get_inspector()
	var row := inspector.find_child("CombinedPropertyRow150", true, false) as EditorProperty
	var history_manager := get_undo_redo()
	var scene_id := history_manager.get_object_history_id(target)
	var history := history_manager.get_history_undo_redo(scene_id)
	var bound: bool = row != null and row.get_edited_object() == target and inspector.get_edited_object() == target and history != null
	var refused := false
	var readonly := false
	var applied := false
	var undone := false
	var redone := false
	var persisted := false
	var legacy := false
	var grouped_actions := 0
	var raw_actions := 0
	var raw_partial_undo := false
	var row_id := 0
	var external: Array[bool] = [false, false, false, false]
	if bound:
		row_id = row.get_instance_id()
		history_manager.clear_history(scene_id)
		external = _external_actions(plugin, target, history_manager, scene_id)
		var invalid_modes := ["wrong", "duplicate", "nonfinite", "wrong_packed", "unpacked",
			"byte_low", "byte_high", "int_low", "int_high", "float_overflow", "float_nan", "double_infinity", "point_overflow",
			"text_nul", "text_bom", "name_nul", "name_bom", "path_nul", "path_bom", "labels_nul", "labels_bom"]
		refused = true
		for mode in invalid_modes:
			var declined: bool = not plugin.call("submit", mode)
			refused = declined and _matches(target, false) and history.get_history_count() == 0 and refused
		row.set_read_only(true)
		readonly = not plugin.call("submit", "valid") and _matches(target, false) and history.get_history_count() == 0
		row.set_read_only(false)
		var submitted: bool = plugin.call("submit", "valid")
		grouped_actions = history.get_history_count()
		applied = submitted and _matches(target, true) and grouped_actions == 1 \
			and history.get_current_action_name() == "Combined Properties"
		undone = history.has_undo() and history.undo() and _matches(target, false) and history.get_history_count() == 1
		redone = history.has_redo() and history.redo() and _matches(target, true) and history.get_history_count() == 1
		EditorInterface.save_scene_as(PATH, false)
		var pack := ResourceLoader.load(PATH, "PackedScene", ResourceLoader.CACHE_MODE_IGNORE) as PackedScene
		var copy := pack.instantiate() as Sprite2D if pack != null else null
		persisted = copy != null and _matches(copy, true, true)
		if copy != null:
			copy.free()
		var restored: bool = history.undo() and _matches(target, false)
		history_manager.clear_history(scene_id)
		var reapplied: bool = plugin.call("submit", "typed_labels") and _matches(target, true)
		persisted = persisted and restored and reapplied and history.get_history_count() == 1
		# Without a preassigned scene history, the native signal creates separate actions on beta3.
		history_manager.clear_history(scene_id)
		var raw_error := row.emit_signal("multiple_properties_changed", PackedStringArray(["position", "modulate"]),
			[Vector2(30, 40), Color(0.5, 0.5, 0.5, 1)], false)
		raw_actions = history.get_history_count()
		raw_partial_undo = history.undo() and target.position == Vector2(30, 40) \
			and target.modulate == Color(0.25, 0.5, 0.75, 1)
		legacy = raw_error == OK and raw_actions == 2 and raw_partial_undo
		history_manager.clear_history(scene_id)
	remove_inspector_plugin(plugin)
	EditorInterface.inspect_object(null, "", true)
	await _frames(8)
	var detached: bool = not plugin.call("submit", "valid")
	if plugin.has_method("dispose_reference"):
		plugin.call("dispose_reference")
	plugin = null
	await _frames(5)
	var cleanup := row_id != 0 and not is_instance_id_valid(row_id) and not is_instance_id_valid(plugin_id)
	var flags := [bound, refused, readonly, applied, undone, redone, persisted, legacy, detached, cleanup]
	var failures := flags.count(false) + external.count(false)
	print(PREFIX + "PENDING scene_preserved=%s global_preserved=%s global_redo_preserved=%s unassigned_unobservable=%s" % external)
	print(PREFIX + "HISTORY grouped=%d raw=%d raw_partial_undo=%s" % [grouped_actions, raw_actions, raw_partial_undo])
	print(PREFIX + "SCENE bound=%s refused=%s readonly=%s applied=%s undone=%s redone=%s persisted=%s legacy=%s detached=%s cleanup=%s" % flags)
	print(PREFIX + "RESULT failures=%s" % failures)
	get_tree().quit(failures)
