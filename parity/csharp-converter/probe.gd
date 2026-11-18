@tool
extends EditorPlugin

const SCENE := "res://convert/convert_scene.tscn"
const LABEL := "Convert to SphereShape3D"
const COLLECTOR := "res://scripts/MixerPostProcessGc.cs"

var failures := 0
var callback_log := ""

func _enter_tree() -> void:
	_run.call_deferred()

func _frames(count: int) -> void:
	for frame in count:
		await get_tree().process_frame

func _check(ok: bool, detail: String) -> void:
	if not ok:
		failures += 1
		print("CSHARP_CONVERTER_FAIL ", detail)

func _log() -> String:
	return FileAccess.get_file_as_string(callback_log) if FileAccess.file_exists(callback_log) else ""

func _menu(node: CollisionShape3D) -> PopupMenu:
	var editor := get_editor_interface()
	editor.inspect_object(node.get_parent())
	await _frames(3)
	editor.inspect_object(node)
	await _frames(5)
	for property in editor.get_inspector().find_children("*", "EditorPropertyResource", true, false):
		if property.get_edited_property() != &"shape":
			continue
		var pickers := property.find_children("*", "EditorResourcePicker", true, false)
		if pickers.is_empty():
			continue
		var picker: EditorResourcePicker = pickers[0]
		for button in picker.find_children("*", "Button", true, false):
			if button.theme_type_variation == &"EditorInspectorFlatButton" and button.toggle_mode:
				button.pressed.emit()
				await _frames(3)
				var menus := picker.find_children("*", "PopupMenu", true, false)
				return menus[0] if not menus.is_empty() else null
	return null

func _conversion_item(menu: PopupMenu) -> int:
	if menu != null:
		for index in menu.item_count:
			if menu.get_item_text(index) == LABEL:
				return index
	return -1

func _run() -> void:
	callback_log = OS.get_environment("GODOT_KOTLIN_PIPELINE_LOG")
	await _frames(20)
	var editor := get_editor_interface()
	editor.open_scene_from_path(SCENE)
	for frame in 160:
		var attached := editor.get_edited_scene_root()
		if attached != null and attached.scene_file_path == SCENE and attached.is_inside_tree():
			break
		await get_tree().process_frame
	var root := editor.get_edited_scene_root()
	var node: CollisionShape3D = root.get_node_or_null("Shape") if root != null else null
	if node == null or not node.shape is BoxShape3D:
		_check(false, "the editor did not open the BoxShape3D fixture")
		get_tree().quit(1)
		return

	for round in 2:
		var box := BoxShape3D.new()
		box.size = Vector3(2.0 + round * 2.0, 1, 1)
		node.shape = box
		var converter := EditorResourceConversionPlugin.new()
		converter.set_script(load("@SCRIPT@"))
		var weak := weakref(converter)
		add_resource_conversion_plugin(converter)
		var mark := _log().length()
		var menu: PopupMenu = await _menu(node)
		var index := _conversion_item(menu)
		var offered := index >= 0
		if offered:
			menu.id_pressed.emit(menu.get_item_id(index))
			await _frames(5)
		if menu != null:
			menu.hide()
		var radius := (round + 1) * 1.0
		var converted := node.shape is SphereShape3D and is_equal_approx(node.shape.radius, radius)
		var input_unchanged := box.size == Vector3(2.0 + round * 2.0, 1, 1)
		var handled := "convert:handles:BoxShape3D=true"
		var target := "convert:to"
		var converted_event := "convert:convert:BoxShape3D size.x=%s -> SphereShape3D radius=%s" % [box.size.x, radius]
		var activity := _log().substr(mark).split("\n", false)
		var callbacks := handled in activity and target in activity and converted_event in activity \
			and activity.find(handled) < activity.find(target) and activity.find(target) < activity.find(converted_event)
		mark = _log().length()
		var wrong_menu: PopupMenu = await _menu(node)
		var wrong_type_refused := wrong_menu != null and _conversion_item(wrong_menu) < 0 \
			and _log().substr(mark).strip_edges() == "convert:handles:SphereShape3D=false"
		if wrong_menu != null:
			wrong_menu.hide()

		remove_resource_conversion_plugin(converter)
		converter = null
		await _frames(6)
		if weak.get_ref() != null and ResourceLoader.exists(COLLECTOR):
			var collector: RefCounted = load(COLLECTOR).new()
			collector.call("collect_wrappers")
			await _frames(6)
		var cleaned := weak.get_ref() == null
		var output := "res://convert/converted_%d.tres" % round
		var persisted := false
		if converted and node.shape is SphereShape3D and is_equal_approx(node.shape.radius, radius):
			if ResourceSaver.save(node.shape, output) == OK:
				var loaded: Resource = ResourceLoader.load(output, "SphereShape3D", ResourceLoader.CACHE_MODE_IGNORE)
				persisted = loaded is SphereShape3D and is_equal_approx(loaded.radius, radius)
		node.shape = box
		mark = _log().length()
		var off_menu: PopupMenu = await _menu(node)
		var disabled := off_menu != null and _conversion_item(off_menu) < 0 and _log().substr(mark) == ""
		if off_menu != null:
			off_menu.hide()
		_check(offered and converted and input_unchanged and callbacks and wrong_type_refused and cleaned and persisted and disabled,
			"Inspector converter round " + str(round) + " " + str(activity))
		print("CSHARP_CONVERTER round=", round, " offered=", offered, " converted=", converted, " input_unchanged=", input_unchanged,
			" callbacks=", callbacks, " refused=", wrong_type_refused, " cleaned=", cleaned, " persisted=", persisted, " disabled=", disabled)
	editor.inspect_object(root)
	await _frames(5)
	print("CSHARP_CONVERTER_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)
