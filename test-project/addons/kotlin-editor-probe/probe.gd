@tool
extends EditorPlugin

var failures := 0

func _enter_tree() -> void:
	if OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "1":
		call_deferred("_verify")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "tool":
		call_deferred("_verify_tool")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "workflow_a":
		call_deferred("_workflow_a")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "workflow_b":
		call_deferred("_workflow_b")

# P3-1 — the editor workflow a developer performs, driven through the editor's own APIs (not the runtime ones):
# editor A builds a scene with two Kotlin scripts, edits scalar/object/resource/container exports through the editor
# UndoRedo (what the Inspector calls), undoes and redoes, connects a Kotlin signal to a Kotlin method the way the
# Connections dock does (CONNECT_PERSIST), saves through EditorInterface and screenshots itself; editor B (a fresh
# process) reopens the scene and reads it all back. `dev.py verify-editor-workflow` then runs the saved scene.
const WORKFLOW_SCENE := "res://scene/editor_workflow.tscn"

func _frames(n: int) -> void:
	for i in n:
		await get_tree().process_frame

func _shot(name: String) -> void:
	var dir := OS.get_environment("GODOT_KOTLIN_SHOT_DIR")
	var tex = get_editor_interface().get_base_control().get_viewport().get_texture()
	var img = tex.get_image() if tex != null else null
	_check(img != null and img.get_width() > 0, "the editor viewport gave no image for %s" % name)
	if img != null and dir != "":
		_check(img.save_png(dir.path_join(name)) == OK, "could not save %s" % name)
		print("EDITOR_WORKFLOW_SHOT ", name, " ", img.get_width(), "x", img.get_height())

# A file written behind the editor's back is unknown to its filesystem until scanned; open only once it is known,
# then wait (bounded) for the scene tab to become the edited root.
func _open_workflow_scene():
	var fs := get_editor_interface().get_resource_filesystem()
	fs.update_file(WORKFLOW_SCENE)
	for i in 300:
		if fs.get_file_type(WORKFLOW_SCENE) != "" and not fs.is_scanning():
			break
		await get_tree().process_frame
	get_editor_interface().open_scene_from_path(WORKFLOW_SCENE)
	for i in 300:
		var root = get_editor_interface().get_edited_scene_root()
		if root != null and root.scene_file_path == WORKFLOW_SCENE:
			return root
		await get_tree().process_frame
	return null

const WORKFLOW_ITEM := "res://scene/editor_workflow_item.tres"

func _picker_new_item():
	var picker := EditorResourcePicker.new()
	picker.base_type = "KotlinItem"
	picker.custom_minimum_size = Vector2(240, 32)
	picker.position = Vector2(400, 300)
	get_editor_interface().get_base_control().add_child(picker)
	await _frames(5)
	var edit_button: Button = null
	for child in picker.get_children():
		if child is Button and child.toggle_mode:
			edit_button = child
	_check(edit_button != null, "the picker has no edit button")
	if edit_button == null:
		picker.queue_free()
		return null
	var at_local := edit_button.get_global_rect().get_center()
	for pressed in [true, false]:
		var click := InputEventMouseButton.new()
		click.button_index = MOUSE_BUTTON_LEFT
		click.pressed = pressed
		click.position = at_local
		click.global_position = at_local
		edit_button.get_viewport().push_input(click, true)
		await _frames(2)
	var menu: PopupMenu = null
	for child in picker.get_children(true):
		if child is PopupMenu:
			menu = child
	_check(menu != null and menu.visible, "a real click on the picker's edit button did not open its menu")
	var id := -1
	var labels := []
	if menu != null:
		for i in menu.item_count:
			labels.append(menu.get_item_text(i))
			if menu.get_item_text(i).contains("KotlinItem"):
				id = menu.get_item_id(i)
	print("EDITOR_WORKFLOW_PICKER items=", labels)
	_check(id >= 0, "the picker menu does not offer KotlinItem: %s" % str(labels))
	if id >= 0:
		await _frames(5)
		_shot_window(menu, "editor-workflow-picker.png")
		menu.id_pressed.emit(id)
		menu.hide()
	await _frames(2)
	var made = picker.edited_resource
	picker.queue_free()
	return made

func _shot_window(window: Window, name: String) -> void:
	var dir := OS.get_environment("GODOT_KOTLIN_SHOT_DIR")
	var img = window.get_texture().get_image() if window.get_texture() != null else null
	_check(img != null and img.get_width() > 0, "the window gave no image for %s" % name)
	if img != null and dir != "":
		_check(img.save_png(dir.path_join(name)) == OK, "could not save %s" % name)
		print("EDITOR_WORKFLOW_SHOT ", name, " ", img.get_width(), "x", img.get_height())

func _workflow_a() -> void:
	await _frames(10)
	var root := Node2D.new()
	root.name = "EditorWorkflow"
	var player := Node2D.new()
	player.name = "Player"
	root.add_child(player)
	player.owner = root
	player.set_script(load("res://scripts/player.kt"))
	var holder := Node2D.new()
	holder.name = "Holder"
	root.add_child(holder)
	holder.owner = root
	holder.set_script(load("res://scripts/export_holder.kt"))
	var packed := PackedScene.new()
	_check(packed.pack(root) == OK, "packing the new scene failed")
	_check(ResourceSaver.save(packed, WORKFLOW_SCENE) == OK, "saving the new scene failed")
	root.free()
	var edited = await _open_workflow_scene()
	_check(edited != null and edited.name == "EditorWorkflow", "the new scene did not open in the editor")
	if edited == null:
		_workflow_done("A")
		return
	player = edited.get_node("Player")
	holder = edited.get_node("Holder")
	_check(player.get_script().resource_path == "res://scripts/player.kt" and holder.get_script().resource_path == "res://scripts/export_holder.kt",
		"the two Kotlin scripts are not mounted on the edited nodes")
	var style := Resource.new()
	style.resource_name = "workflow-style"
	var manager := get_undo_redo()
	manager.create_action("Kotlin workflow edits", 0, edited, false, false)
	manager.add_do_property(player, "speed", 7.5)
	manager.add_undo_property(player, "speed", player.get("speed"))
	manager.add_do_property(player, "title", "Hero")
	manager.add_undo_property(player, "title", player.get("title"))
	manager.add_do_property(player, "lives", 9)
	manager.add_undo_property(player, "lives", player.get("lives"))
	manager.add_do_property(holder, "target", player)
	manager.add_undo_property(holder, "target", holder.get("target"))
	manager.add_do_property(holder, "style", style)
	manager.add_undo_property(holder, "style", holder.get("style"))
	manager.add_do_property(holder, "queue", [1, 2, 3])
	manager.add_undo_property(holder, "queue", holder.get("queue"))
	manager.commit_action()
	_check(player.get("speed") == 7.5 and player.get("title") == "Hero" and holder.get("target") == player
			and holder.get("style") == style and holder.get("queue") == [1, 2, 3], "the edits did not land")
	var history := manager.get_history_undo_redo(manager.get_object_history_id(edited))
	history.undo()
	_check(player.get("speed") == 1.0 and player.get("title") == "Player" and holder.get("target") == null
			and holder.get("queue") == [], "undo did not restore the defaults")
	history.redo()
	_check(player.get("speed") == 7.5 and holder.get("target") == player and holder.get("queue") == [1, 2, 3],
		"redo did not re-apply the edits")
	_check(player.connect("kotlin_damaged", Callable(holder, "kotlin_hit"), CONNECT_PERSIST) == OK,
		"connecting kotlin_damaged → kotlin_hit failed")
	get_editor_interface().mark_scene_as_unsaved()
	_check(get_editor_interface().save_scene() == OK, "EditorInterface.save_scene failed")
	# Revert: in the editor a non-tool script is a placeholder, and the engine's PlaceHolderScriptInstance answers
	# property_can_revert=false for every language (core/object/script_language.h); the Inspector's revert arrow is
	# PropertyUtils::get_property_default_value, which asks Script::get_property_default_value. That is the answer
	# checked here, against the defaults declared in player.kt.
	var player_script = player.get_script()
	_check(player_script.get_property_default_value("speed") == 1.0 and player_script.get_property_default_value("lives") == 3
			and player_script.get_property_default_value("title") == "Player",
		"the revert baseline is %s / %s / %s" % [player_script.get_property_default_value("speed"),
			player_script.get_property_default_value("lives"), player_script.get_property_default_value("title")])
	# P3-2b — the editor's own resource picker, base type KotlinItem: its menu is opened with a real mouse click on the
	# picker's edit button, offers "New KotlinItem" from the global-class list, and creating through it builds a
	# Kotlin-scripted Resource the same way the Inspector does (EditorData.script_class_instance).
	var item = await _picker_new_item()
	_check(item != null and item.get_script() != null and item.get_script().get_global_name() == &"KotlinItem",
		"the resource picker did not create a KotlinItem: %s" % str(item))
	if item != null:
		item.set("title", "shield")
		item.set("power", 4)
		_check(ResourceSaver.save(item, WORKFLOW_ITEM) == OK, "saving the item as .tres failed")
		get_editor_interface().get_resource_filesystem().update_file(WORKFLOW_ITEM)
		var external = load(WORKFLOW_ITEM)
		manager.create_action("Kotlin workflow item", 0, edited, false, false)
		manager.add_do_property(holder, "style", external)
		manager.add_undo_property(holder, "style", holder.get("style"))
		manager.commit_action()
		_check(holder.get("style") == external, "the external item did not land on the holder")
		get_editor_interface().mark_scene_as_unsaved()
		_check(get_editor_interface().save_scene() == OK, "saving the scene with the external item failed")
		await _frames(10)
		var text := FileAccess.get_file_as_string(WORKFLOW_SCENE)
		_check(text.contains('path="%s"' % WORKFLOW_ITEM), "the scene does not reference the external .tres:\n%s" % text)
	# Show what was edited: the 2D screen and the holder in the Inspector (target / style / queue visible there).
	get_editor_interface().set_main_screen_editor("2D")
	get_editor_interface().edit_node(holder)
	await _frames(20)
	_shot("editor-workflow-a.png")
	_workflow_done("A")

func _workflow_b() -> void:
	await _frames(10)
	var edited = await _open_workflow_scene()
	_check(edited != null and edited.name == "EditorWorkflow", "the saved scene did not reopen")
	if edited == null:
		_workflow_done("B")
		return
	var player = edited.get_node("Player")
	var holder = edited.get_node("Holder")
	_check(player.get("speed") == 7.5 and player.get("title") == "Hero" and player.get("lives") == 9, "the scalar edits did not persist")
	_check(holder.get("target") == player, "the object export did not persist: %s" % str(holder.get("target")))
	var style = holder.get("style")
	_check(style is Resource, "the resource export did not persist: %s" % str(style))
	_check(holder.get("queue") == [1, 2, 3], "the container export did not persist: %s" % str(holder.get("queue")))
	var persisted := false
	for connection in player.get_signal_connection_list("kotlin_damaged"):
		if connection["callable"].get_object() == holder and connection["callable"].get_method() == &"kotlin_hit" \
				and int(connection["flags"]) & CONNECT_PERSIST:
			persisted = true
	_check(persisted, "the kotlin_damaged → kotlin_hit connection did not persist")
	_check(style is Resource and style.resource_path == WORKFLOW_ITEM and style.get("title") == "shield"
			and style.get("power") == 4, "the external KotlinItem did not come back: %s" % str(style))
	# In the editor KotlinItem is not @Tool, so it is a placeholder like a non-tool GDScript resource: its exported
	# values are there, its methods are not. The game phase calls kotlin_describe on the real instance.
	get_editor_interface().set_main_screen_editor("2D")
	get_editor_interface().edit_node(player)
	await _frames(20)
	_shot("editor-workflow-b.png")
	_workflow_done("B")

func _workflow_done(phase: String) -> void:
	print("EDITOR_WORKFLOW_", phase, "_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)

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
		var processed_before := int(node.call("kotlin_processed"))
		for i in 10:
			await get_tree().process_frame
		var processed_after := int(node.call("kotlin_processed"))
		print("EDITOR_TOOL_PROCESS before=", processed_before, " after=", processed_after)
		_check(processed_after >= processed_before + 5, "the tool script's _process does not run in the editor: %d → %d" % [processed_before, processed_after])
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
