@tool
extends EditorPlugin

const FACTORY := "@SCRIPT@"
const SCENE := "res://registered_types.tscn"
const ICONLESS := "KotlinParityIconlessNode"
const WITH_ICON := "KotlinParityNodeWithIcon"
var subject: EditorPlugin
var add_button: Button

func _enter_tree() -> void:
	run.call_deferred()

func frames(count: int = 12) -> void:
	for frame in count:
		await get_tree().process_frame

func run() -> void:
	await frames()
	if DisplayServer.get_name() != "headless":
		result(false)
		return
	EditorInterface.open_scene_from_path(SCENE)
	await frames()
	var root := EditorInterface.get_edited_scene_root()
	for dock in EditorInterface.get_base_control().find_children("*", "SceneTreeDock", true, false):
		for button in dock.find_children("*", "Button", true, false):
			if button.tooltip_text == "Add/Create a New Node.":
				add_button = button
				break
	if root == null or root.scene_file_path != SCENE or add_button == null:
		print("CUSTOM_TYPE_SETUP root=", root, " button=", add_button)
		result(false)
		return
	if not FACTORY.is_empty():
		subject = load(FACTORY).new()
		if subject == null:
			result(false)
			return
		add_child(subject)
	var script := load("res://payload.gd") as Script
	var icon_script := load("res://payload_with_icon.gd") as Script
	var texture := ImageTexture.create_from_image(Image.create_empty(23, 17, false, Image.FORMAT_RGBA8))
	var texture_id := texture.get_instance_id()
	var absent := await observes_missing(ICONLESS)
	register_type(ICONLESS, script, null)
	register_type(WITH_ICON, icon_script, texture)
	var ordinary := await create_type(ICONLESS, script, -1)
	var icon := await create_type(WITH_ICON, icon_script, texture_id)
	texture = null
	var retained := is_instance_id_valid(texture_id)
	var original := root.get_node_or_null(ICONLESS)
	if original != null:
		original.set("skill_level", 19)
	EditorInterface.save_scene_as(SCENE, false)
	var saved := FileAccess.get_file_as_string(SCENE).contains("skill_level = 19")
	unregister_type(ICONLESS)
	unregister_type(WITH_ICON)
	var removed := await observes_missing(ICONLESS) and await observes_missing(WITH_ICON)
	var object_stays: bool = original != null and original.call("payload_stamp") == "custom-type:19"
	EditorInterface.close_scene()
	await frames()
	EditorInterface.open_scene_from_path(SCENE)
	await frames()
	root = EditorInterface.get_edited_scene_root()
	var reloaded_child := root.get_node_or_null(ICONLESS) if root != null else null
	var reloaded: bool = reloaded_child != null and reloaded_child.get_script() == script \
		and reloaded_child.call("payload_stamp") == "custom-type:19"
	var still_removed := await observes_missing(ICONLESS)
	register_type(ICONLESS, script, null)
	var back := await listed_after_register(ICONLESS)
	unregister_type(ICONLESS)
	var gone := await observes_missing(ICONLESS)
	EditorInterface.close_scene()
	await frames()
	var released := not is_instance_id_valid(texture_id)
	var cleaned := not is_instance_valid(reloaded_child)
	if subject != null:
		var owner_id := subject.get_instance_id()
		subject.free()
		subject = null
		cleaned = cleaned and not is_instance_id_valid(owner_id)
	print("EDITOR_CUSTOM_TYPE_SHARED absent=", absent, " ordinary=", ordinary,
		" custom_icon=", icon, " retained=", retained, " removed=", removed,
		" saved=", saved, " object_stays=", object_stays, " reloaded=", reloaded,
		" still_removed=", still_removed, " reregistered=", back, " gone=", gone,
		" icon_released=", released, " cleaned=", cleaned)
	result(absent and ordinary and icon and retained and removed and saved and object_stays
		and reloaded and still_removed and back and gone and released and cleaned)

func register_type(type: String, script: Script, icon: Texture2D) -> void:
	if subject == null:
		add_custom_type(type, "Node2D", script, icon)
	else:
		subject.call("register_type", type, script, icon)

func unregister_type(type: String) -> void:
	if subject == null:
		remove_custom_type(type)
	else:
		subject.call("unregister_type", type)

func show_type(title: String) -> Dictionary:
	EditorInterface.get_selection().clear()
	EditorInterface.get_editor_settings().set_project_metadata("dialog_bounds", "create_new_node", Rect2())
	add_button.pressed.emit()
	await frames()
	for dialog in get_tree().root.find_children("*", "ConfirmationDialog", true, false):
		if not dialog.visible or dialog.title != "Create New Node":
			continue
		var line: LineEdit
		var matches: Tree
		for member in dialog.find_children("*", "LineEdit", true, false):
			if member.accessibility_name == "Search":
				line = member
		for member in dialog.find_children("*", "Tree", true, false):
			if member.accessibility_name == "Matches:":
				matches = member
		if line == null or matches == null:
			return {}
		line.text = title
		line.text_changed.emit(title)
		await frames()
		return {"dialog": dialog, "match": exact_row(matches.get_root(), title)}
	print("CUSTOM_TYPE_DIALOG not visible")
	return {}

func exact_row(item: TreeItem, title: String) -> TreeItem:
	if item == null:
		return null
	if item.get_text(0) == title:
		return item
	var child := item.get_first_child()
	while child != null:
		var found := exact_row(child, title)
		if found != null:
			return found
		child = child.get_next()
	return null

func expects_listing(title: String, listed: bool) -> bool:
	var found := await show_type(title)
	if found.is_empty():
		return false
	var valid: bool = (found.match != null) == listed
	found.dialog.get_cancel_button().pressed.emit()
	await frames()
	return valid

func listed_after_register(title: String) -> bool:
	return await expects_listing(title, true)

func observes_missing(title: String) -> bool:
	return await expects_listing(title, false)

func create_type(title: String, script: Script, custom_icon_id: int) -> bool:
	var found := await show_type(title)
	if found.is_empty() or found.match == null:
		if not found.is_empty():
			found.dialog.get_cancel_button().pressed.emit()
		return false
	var row: TreeItem = found.match
	var actual_icon := row.get_icon(0)
	var icon_valid := actual_icon == null if custom_icon_id == -1 else actual_icon != null and actual_icon.get_instance_id() == custom_icon_id
	row.select(0)
	found.dialog.get_ok_button().pressed.emit()
	await frames()
	var root := EditorInterface.get_edited_scene_root()
	var child := root.get_node_or_null(title)
	var attached: bool = child is Node2D and child.get_script() == script and child.owner == root
	var applied: bool = attached and child.call("payload_stamp") == "custom-type:7"
	print("CUSTOM_TYPE_CREATE title=", title, " icon_valid=", icon_valid,
		" attached=", attached, " applied=", applied, " want_icon=", custom_icon_id,
		" got_icon=", actual_icon.get_instance_id() if actual_icon != null else -1)
	return icon_valid and applied

func result(passed: bool) -> void:
	print("EDITOR_CUSTOM_TYPE_RESULT failures=", 0 if passed else 1)
	get_tree().quit(0 if passed else 1)
