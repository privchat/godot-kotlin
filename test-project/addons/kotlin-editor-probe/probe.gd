@tool
extends EditorPlugin

var failures := 0

func _enter_tree() -> void:
	if OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "1":
		call_deferred("_verify")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "tool":
		call_deferred("_verify_tool")

# P1-9: `@Tool` — scene/tool_preview.tscn's node carries a real Kotlin instance in the editor, its lifecycle ran
# once, the scene's saved value reached it, and an Inspector-style write lands on the instance (not a placeholder).
func _verify_tool() -> void:
	for i in 10:
		await get_tree().process_frame
	var root = get_editor_interface().get_edited_scene_root()
	_check(root != null, "no edited scene")
	if root != null:
		var node = root.get_node("Tool")
		var script = node.get_script()
		_check(script != null and script.is_tool(), "tool_store.kt does not answer is_tool()")
		_check(script != null and script.can_instantiate(), "a tool script cannot instantiate in the editor")
		var state := str(node.call("kotlin_state"))
		print("EDITOR_TOOL_STATE=", state)
		_check(state == "script=ToolStore enter=1 ready=1 label=from-scene", "the tool instance answered %s" % state)
		node.set("label", "edited")
		var after := str(node.call("kotlin_state"))
		_check(after.ends_with("label=edited"), "an editor write did not reach the tool instance: %s" % after)
		var probe = KotlinScript.new()
		var counters: String = probe.probe_state()
		print("EDITOR_TOOL_COUNTERS=", counters)
		_check(counters.contains("instance_create=1 ") and counters.contains("ready=1 "), "the editor did not build exactly one tool instance: %s" % counters)
		probe = null
	print("EDITOR_TOOL_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)

func _verify() -> void:
	for i in 10:
		await get_tree().process_frame
	var root = get_editor_interface().get_edited_scene_root()
	_check(root != null, "no edited scene")
	if root != null:
		var player = root.get_node("Player")
		_check(not player.get_script().can_instantiate(), "ordinary script can execute in editor")
		_check(player.get("title") == "Player" and player.get("active") == true, "placeholder defaults missing")
		_check(player.get("speed") == 100.0, "scene override did not populate placeholder")
		get_editor_interface().edit_node(player)
		await get_tree().process_frame
		await get_tree().process_frame
		var rows := _property_rows(get_editor_interface().get_inspector())
		print("EDITOR_PLACEHOLDER_ROWS=", rows)
		_check(rows.has("speed") and rows.has("title") and rows.has("active"), "Inspector did not create exported property rows")
		var manager := get_undo_redo()
		manager.create_action("Kotlin property probe", 0, player, false, false)
		manager.add_do_property(player, "title", "Undo probe")
		manager.add_undo_property(player, "title", "Player")
		manager.commit_action()
		_check(player.get("title") == "Undo probe", "editor property do failed")
		var history := manager.get_history_undo_redo(manager.get_object_history_id(player))
		history.undo()
		_check(player.get("title") == "Player", "editor property undo failed")
		history.redo()
		_check(player.get("title") == "Undo probe", "editor property redo failed")
		player.set("title", "Editor saved")
		player.set("active", false)
		# Engine placeholders use Script defaults for standard Inspector revert. Object's
		# property_can_revert is the custom-revert hook, which placeholders do not override.
		var default_title = player.get_script().get_property_default_value("title")
		_check(default_title == "Player", "placeholder script default wrong")
		player.set("title", default_title)
		_check(player.get("title") == "Player", "placeholder default could not be restored")
		player.set("title", "Editor saved")
		var packed := PackedScene.new()
		_check(packed.pack(root) == OK, "editor scene pack failed")
		_check(ResourceSaver.save(packed, "user://editor-placeholder.tscn") == OK, "editor scene save failed")
		var loaded = ResourceLoader.load("user://editor-placeholder.tscn", "", ResourceLoader.CACHE_MODE_IGNORE)
		if loaded != null:
			var copy = loaded.instantiate()
			_check(copy.get_node("Player").get("title") == "Editor saved", "editor placeholder value was not restored")
			_check(copy.get_node("Player").get("active") == false, "editor Boolean was not restored")
			copy.free()
		else:
			_check(false, "editor scene reload failed")
		var probe = KotlinScript.new()
		var state: String = probe.probe_state()
		print("EDITOR_PLACEHOLDER_STATE=", state)
		_check(state.contains("instance_create=0 ") and state.contains("ready=0 "), "editor ran Kotlin game code")
		probe = null
	print("EDITOR_PLACEHOLDER_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("EDITOR_PLACEHOLDER_FAIL: ", detail)

func _property_rows(node: Node) -> PackedStringArray:
	var rows := PackedStringArray()
	if node is EditorProperty:
		rows.append(node.get_edited_property())
	for child in node.get_children():
		rows.append_array(_property_rows(child))
	return rows
