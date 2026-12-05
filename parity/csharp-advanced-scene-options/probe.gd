@tool
extends EditorPlugin

const SOURCE := "res://scene.gltf"
const ENABLED := "author/advanced_enabled"
const SCORE := "author/advanced_score"
const DEFAULT_MATH := {
	"offset": Vector2(0.25, -0.5),
	"extent": Vector2i(2, 3),
	"direction": Vector3(-1, 0.5, 0.25),
	"anchor": Vector3i(-2147483648, 0, 2147483647),
	"region": Rect2i(1, 2, 3, 4),
	"tint": Color.RED,
}
const EDITED_MATH := {
	"offset": Vector2(-0.75, 0.5),
	"extent": Vector2i(4, 7),
	"direction": Vector3(0.5, -0.25, -1),
	"anchor": Vector3i(2147483647, 1, -2147483648),
	"region": Rect2i(-1, 6, 2, 3),
	"tint": Color.LIME,
}


func _enter_tree() -> void:
	_probe.call_deferred()


func _find(item: TreeItem, wanted: String, metadata: bool) -> TreeItem:
	while item != null:
		if (str(item.get_metadata(0)) if metadata else item.get_text(0)) == wanted:
			return item
		var child := _find(item.get_first_child(), wanted, metadata)
		if child != null:
			return child
		item = item.get_next()
	return null


func _open() -> ConfirmationDialog:
	var filesystem := EditorInterface.get_resource_filesystem()
	var dock := EditorInterface.get_file_system_dock()
	var activated := false
	for frame in range(300):
		await get_tree().process_frame
		if filesystem.is_scanning() or not dock.is_visible_in_tree():
			continue
		if ResourceLoader.get_resource_type(SOURCE) != "PackedScene":
			continue
		if frame % 10 == 0:
			dock.navigate_to_path(SOURCE)
		for tree: Tree in dock.find_children("*", "Tree", true, false):
			var file := _find(tree.get_root(), SOURCE, true)
			if file != null:
				file.select(0)
				if tree.get_selected() == file:
					tree.item_activated.emit()
					activated = true
					break
		if activated:
			break
	if not activated:
		return null
	for _frame in range(30):
		await get_tree().process_frame
		for dialog: ConfirmationDialog in get_tree().root.find_children("*", "ConfirmationDialog", true, false):
			if dialog.visible and dialog.title.begins_with("Advanced Import Settings"):
				return dialog
	return null

func _target(dialog: ConfirmationDialog) -> Object:
	for tree: Tree in dialog.find_children("*", "Tree", true, false):
		var target := _find(tree.get_root(), "Target", false)
		if target != null:
			target.select(0)
			tree.cell_selected.emit()
			break
	await get_tree().process_frame
	for inspector: EditorInspector in dialog.find_children("*", "EditorInspector", true, false):
		var edited := inspector.get_edited_object()
		if edited != null and edited.get_class() == "SceneImportSettingsData":
			return edited
	return null


func _has(object: Object, property: String) -> bool:
	for row: Dictionary in object.get_property_list():
		if row.name == property:
			return true
	return false


func _range_hint(object: Object) -> bool:
	for row: Dictionary in object.get_property_list():
		if row.name == SCORE:
			return row.type == TYPE_INT and row.hint == PROPERTY_HINT_RANGE and row.hint_string == "0,100,1"
	return false


func _math_absent(data: Object) -> bool:
	for key in DEFAULT_MATH:
		if _has(data, "author/advanced_" + key):
			return false
	return true


func _math_properties(data: Object, expected: Dictionary) -> bool:
	var found := {}
	for row: Dictionary in data.get_property_list():
		found[row.name] = row.type
	for key in expected:
		var property: String = "author/advanced_" + key
		if found.get(property) != typeof(expected[key]) or data.get(property) != expected[key]:
			return false
	return true


func _math_metadata(node: Node, expected: Dictionary) -> bool:
	for key in DEFAULT_MATH:
		var property: String = "author_advanced_" + key
		if expected.is_empty():
			if node.has_meta(property):
				return false
		else:
			var value: Variant = node.get_meta(property) if node.has_meta(property) else null
			if typeof(value) != typeof(expected[key]) or value != expected[key]:
				return false
	return true


func _options_absent() -> bool:
	var dialog := await _open()
	if dialog == null:
		return false
	var data: Object = await _target(dialog)
	var absent := data != null and not _has(data, ENABLED) and not _has(data, SCORE) and _math_absent(data)
	dialog.hide()
	return absent


func _probe() -> void:
	var extension := EditorScenePostImportPlugin.new()
	extension.set_script(load("@SCRIPT@"))
	add_scene_post_import_plugin(extension)
	var dialog := await _open()
	var hidden := false
	var shown := false
	var refresh := false
	var saved := false
	var sibling_untouched := false
	var math_defaults := false
	var math_saved := false
	if dialog != null:
		var data: Object = await _target(dialog)
		hidden = data != null and _has(data, ENABLED) and not _has(data, SCORE)
		math_defaults = data != null and _math_properties(data, DEFAULT_MATH)
		if hidden:
			data.set(ENABLED, true)
			await get_tree().process_frame
			shown = _range_hint(data) and data.get(SCORE) == 13 and math_defaults
			refresh = extension.call("kotlin_refresh_seen") == true
		if shown:
			data.set(SCORE, 27)
			for key in EDITED_MATH:
				data.set("author/advanced_" + key, EDITED_MATH[key])
			data = null
			dialog.confirmed.emit()
			dialog.hide()
			await get_tree().process_frame
			var imported := ResourceLoader.load(SOURCE, "PackedScene", ResourceLoader.CACHE_MODE_IGNORE_DEEP) as PackedScene
			if imported != null:
				var scene := imported.instantiate()
				var target := scene.get_node_or_null("Target")
				var sibling := scene.get_node_or_null("Sibling")
				saved = target != null and target.has_meta("author_advanced_score") and target.get_meta("author_advanced_score") == 27
				math_saved = target != null and _math_metadata(target, EDITED_MATH)
				saved = saved and math_saved
				sibling_untouched = sibling != null and not sibling.has_meta("author_advanced_score") and _math_metadata(sibling, {})
				scene.free()
		dialog.hide()
	extension.call("set_schema_mode", 1)
	var duplicate := await _options_absent()
	extension.call("set_schema_mode", 2)
	var wide := await _options_absent()
	extension.call("set_schema_mode", 3)
	var overflow := await _options_absent()
	extension.call("set_schema_mode", 0)
	var recovered := false
	var recovered_dialog := await _open()
	if recovered_dialog != null:
		var data: Object = await _target(recovered_dialog)
		recovered = data != null and _has(data, ENABLED) and _range_hint(data) and data.get(SCORE) == 27 and _math_properties(data, EDITED_MATH)
		recovered_dialog.hide()
	remove_scene_post_import_plugin(extension)
	extension.set_script(null)
	extension = null
	var helper := "res://scripts/BuildProfileLifetime.cs"
	if ResourceLoader.exists(helper):
		var lifetime := Node.new()
		lifetime.set_script(load(helper))
		for _i in range(3):
			lifetime.call("CollectWrappers")
			await get_tree().process_frame
		lifetime.free()
	var reopened := await _open()
	var removed := false
	if reopened != null:
		var data: Object = await _target(reopened)
		removed = data != null and not _has(data, ENABLED) and not _has(data, SCORE) and _math_absent(data)
		reopened.hide()
	print("CSHARP_ADVANCED_SCENE_OPTIONS open=", dialog != null, " hidden=", hidden, " shown=", shown,
		" refresh=", refresh, " saved=", saved, " sibling_untouched=", sibling_untouched,
		" duplicate=", duplicate, " wide=", wide, " recovered=", recovered, " removed=", removed)
	print("ADVANCED_SCENE_MATH defaults=", math_defaults, " edited=", math_saved, " overflow_atomic=", overflow,
		" recovered=", recovered, " unregistered=", removed)
	get_tree().quit(0 if overflow and hidden and shown and refresh and saved and sibling_untouched and duplicate and wide and recovered and removed else 1)
