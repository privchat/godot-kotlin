@tool
extends EditorPlugin

const INPUT := {"hp": 67, "title": "CAPTAIN", "lives": 27, "count": 4294967296, "ratio": 2.5,
	"pace": 4.25, "armed": false, "speed": 41, "stance": 2, "label": "edited", "tag": &"changed"}
const PARENT := {"hp": 49, "title": "PARENT", "lives": 9, "count": 8589934592, "ratio": 0.25,
	"pace": 2.25, "armed": true, "speed": 52, "stance": 0, "label": "base", "tag": &"base"}
var inherited := OS.get_environment("ACC_INHERITED") == "1"
var failures := 0
var inspector: EditorInspector

func _enter_tree() -> void:
	_run.call_deferred()

func _frames(amount := 4) -> void:
	for i in amount:
		await get_tree().process_frame

func _row(key: String) -> EditorProperty:
	for row in inspector.find_children("*", "EditorProperty", true, false):
		if row.get_edited_property() == key:
			return row
	return null

func _revert(row: EditorProperty) -> bool:
	if row == null:
		return false
	inspector.ensure_control_visible(row)
	await _frames()
	var win := get_window()
	var point := row.get_global_transform_with_canvas() * Vector2(15, row.size.y / 2)
	win.notify_mouse_entered()
	var motion := InputEventMouseMotion.new()
	motion.position = point
	win.push_input(motion, true)
	var click := InputEventMouseButton.new()
	click.button_index = MOUSE_BUTTON_RIGHT
	click.position = point
	for pressed in [true, false]:
		click.pressed = pressed
		win.push_input(click, true)
	await _frames()
	for menu in row.find_children("*", "PopupMenu", true, false):
		if not menu.visible:
			continue
		for i in menu.item_count:
			if menu.get_item_text(i) == "Revert Value" and not menu.is_item_disabled(i):
				menu.set_focused_item(i)
				# The root Window delivers keys to the embedded PopupMenu.
				var enter := InputEventKey.new()
				enter.keycode = KEY_ENTER
				for pressed in [true, false]:
					enter.pressed = pressed
					win.push_input(enter, true)
				await _frames()
				return not menu.visible
		menu.hide()
	return false

func _case(target: Node, key: String) -> void:
	var manager := get_undo_redo()
	var id := manager.get_object_history_id(target)
	manager.clear_history(id)
	var history := manager.get_history_undo_redo(id)
	var before = target.get(key)
	var expected = PARENT[key] if inherited else target.get_script().get_property_default_value(key)
	var clicked := await _revert(_row(key))
	var after = target.get(key)
	var undo := history.has_undo() and history.undo()
	await _frames()
	var restored = target.get(key)
	var redo := history.has_redo() and history.redo()
	await _frames()
	var final_value = target.get(key)
	var ok := clicked and undo and redo and is_same(before, INPUT[key]) and is_same(expected, after) and is_same(before, restored) and is_same(after, final_value)
	print("ACC ", key, " menu=", clicked, " default=", var_to_str(expected), " after=", var_to_str(after),
		" undo=", var_to_str(restored), " redo=", var_to_str(final_value), " ok=", ok)
	if not ok:
		failures += 1
	manager.clear_history(id)

func _run() -> void:
	await _frames(12)
	EditorInterface.open_scene_from_path("res://level.tscn")
	await _frames(12)
	var level := EditorInterface.get_edited_scene_root()
	inspector = EditorInterface.get_inspector()
	for target in [level, level.get_node("Stats")]:
		EditorInterface.edit_node(target)
		await _frames(12)
		for key in INPUT:
			if (key in ["hp", "title"]) == (target == level):
				await _case(target, key)
	EditorInterface.save_scene_as("res://reverted.tscn", false)
	await _frames(12)
	if not FileAccess.file_exists("res://reverted.tscn"):
		failures += 1
	EditorInterface.edit_node(null)
	await _frames(12)
	print("ACC_RESULT failures=", failures)
	get_tree().quit(int(failures != 0))
