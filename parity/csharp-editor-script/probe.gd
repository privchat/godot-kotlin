@tool
extends EditorPlugin

const DISPLAY := "Kotlin Editor Script Probe"
const KEY := "editor_scripts/KotlinEditorScriptProbe"
const CHILD := ^"FromKotlinEditorScript"

func _ready() -> void:
	call_deferred("_probe")

func _frames(n: int) -> void:
	for i in n:
		await get_tree().process_frame

func _palette_action(confirm: bool) -> bool:
	var menu_item := -1
	for menu: PopupMenu in get_tree().root.find_children("*", "PopupMenu", true, false):
		for i in menu.item_count:
			if menu.get_item_text(i) == "Command Palette...":
				menu_item = menu.get_item_id(i)
				menu.id_pressed.emit(menu_item)
				break
		if menu_item != -1:
			break
	await _frames(3)
	var palettes := get_tree().root.find_children("*", "EditorCommandPalette", true, false)
	if menu_item == -1 or palettes.size() != 1:
		return false
	var palette := palettes[0] as ConfirmationDialog
	if not palette or not palette.visible:
		return false
	var inputs := palette.find_children("*", "LineEdit", true, false).filter(func(n): return n.is_visible_in_tree())
	var trees := palette.find_children("*", "Tree", true, false).filter(func(n): return n.is_visible_in_tree())
	if inputs.size() != 1 or trees.size() != 1:
		print("EDITOR_SCRIPT_CONTROLS fields=", inputs.size(), " trees=", trees.size())
		palette.hide()
		return false
	var field := inputs[0] as LineEdit
	field.text = DISPLAY
	field.text_changed.emit(DISPLAY)
	await _frames(2)
	var tree := trees[0] as Tree
	var item := tree.get_root()
	while item and not (item.get_text(0) == DISPLAY and str(item.get_metadata(0)) == KEY):
		item = item.get_next_in_tree()
	if not item:
		print("EDITOR_SCRIPT_MISSING key=", KEY)
		palette.hide()
		return false
	tree.set_selected(item, 0)
	if confirm:
		palette.get_ok_button().pressed.emit()
	else:
		palette.get_cancel_button().pressed.emit()
	await _frames(3)
	return not palette.visible

func _probe() -> void:
	await _frames(20)
	var editor := get_editor_interface()
	var failures := 0
	for scene_name in ["First", "Second"]:
		var path := "res://%s.tscn" % scene_name
		editor.open_scene_from_path(path)
		var root := editor.get_edited_scene_root()
		for frame in 240:
			if root and root.scene_file_path == path and root.is_inside_tree():
				break
			await get_tree().process_frame
			root = editor.get_edited_scene_root()
		if not root or root.scene_file_path != path:
			print("CSHARP_EDITOR_SCRIPT_RESULT failures=1 scene=", scene_name)
			get_tree().quit(1)
			return
		var cancelled := await _palette_action(false)
		cancelled = cancelled and not root.has_node(CHILD)
		var executed := await _palette_action(true)
		var added := root.get_node_or_null(CHILD)
		var authored := added is Node3D and added.owner == root
		var released := false
		if added:
			var weak: WeakRef = weakref(added)
			added.free()
			released = weak.get_ref() == null and not root.has_node(CHILD)
		print("CSHARP_EDITOR_SCRIPT_ROUND scene=%s cancelled=%s executed=%s authored=%s released=%s" % [
			scene_name, cancelled, executed, authored, released])
		if not (cancelled and executed and authored and released):
			failures += 1
	print("CSHARP_EDITOR_SCRIPT_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)
