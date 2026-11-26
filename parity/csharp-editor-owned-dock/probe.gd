@tool
extends EditorPlugin

const ADDON := "editor_owned_dock_parity"
const TITLE := "ParityOwnedDock"
const DOCK := &"parity_owned_dock"
const LABEL := &"parity_owned_label"
const DETACHED := &"parity_owned_detached"


func _ready() -> void:
	call_deferred("_probe")


func _frames(count: int) -> void:
	for frame in count:
		await get_tree().process_frame


func _probe() -> void:
	var editor := get_editor_interface()
	await _frames(10)
	var failures := 0
	var previous_id := 0
	for round_ in 2:
		var empty := editor.get_dock_by_name(TITLE) == null
		Engine.set_meta(DETACHED, false)
		editor.set_plugin_enabled(ADDON, true)
		await _frames(5)
		var dock := editor.get_dock_by_name(TITLE)
		var dock_id := int(Engine.get_meta(DOCK, 0))
		var label_id := int(Engine.get_meta(LABEL, 0))
		var label := instance_from_id(label_id) as Label
		var registered := editor.is_plugin_enabled(ADDON) and dock != null and dock.get_instance_id() == dock_id and dock_id != previous_id
		var typed := registered and dock.default_slot == EditorDock.DOCK_SLOT_MAIN_SCREEN and dock.available_layouts == EditorDock.DOCK_LAYOUT_MAIN_SCREEN
		var content := label != null and label.get_parent() == dock and label.name == "ParityOwnedDockLabel" and label.text == "Owned by plugin"
		if registered:
			dock.make_visible()
		await _frames(5)
		var shown := content and label.is_visible_in_tree()
		if registered:
			dock.close()
		await _frames(3)
		var hidden := registered and content and not label.is_visible_in_tree() and editor.get_dock_by_name(TITLE) == dock
		if registered:
			dock.make_visible()
		await _frames(5)
		var reopened := registered and content and label.is_visible_in_tree()
		editor.set_plugin_enabled(ADDON, false)
		await _frames(5)
		var detached := bool(Engine.get_meta(DETACHED))
		var released := registered and content and not is_instance_id_valid(dock_id) and not is_instance_id_valid(label_id)
		var inactive := editor.get_dock_by_name(TITLE) == null and not editor.is_plugin_enabled(ADDON)
		print("CSHARP_EDITOR_OWNED_DOCK_ROUND round=%d empty=%s registered=%s typed=%s content=%s shown=%s hidden=%s reopened=%s detached=%s released=%s inactive=%s" % [
			round_, empty, registered, typed, content, shown, hidden, reopened, detached, released, inactive])
		if not (empty and registered and typed and content and shown and hidden and reopened and detached and released and inactive):
			failures += 1
		previous_id = dock_id
	for key in [DOCK, LABEL, DETACHED]:
		Engine.remove_meta(key)
	print("CSHARP_EDITOR_OWNED_DOCK_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)
