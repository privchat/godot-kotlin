@tool
extends EditorPlugin

const ADDON := "icon_handoff_author"
const SCREEN := "Node"
const LABEL := "EditorIconHandoffScreen"

func _enter_tree() -> void:
	check_icons.call_deferred()

func frames(count: int) -> void:
	for frame in count:
		await get_tree().process_frame

func check_icons() -> void:
	await frames(12)
	var failures := 0
	for round_ in 2:
		Engine.set_meta(&"icon_handoff_round", round_)
		EditorInterface.set_plugin_enabled(ADDON, true)
		await frames(8)
		var dock := EditorInterface.get_dock_by_name(SCREEN)
		var label := EditorInterface.get_base_control().find_child(LABEL, true, false) as Label
		var checked_dock := dock != null and label != null and label.get_parent() == dock
		var selected_id: int = Engine.get_meta(&"icon_handoff_selected_id", 0)
		var unused_id: int = Engine.get_meta(&"icon_handoff_unused_id", 0)
		var rejected_id: int = Engine.get_meta(&"icon_handoff_rejected_id", 0)
		var no_author_lease := false
		var unused := unused_id != 0 and not is_instance_id_valid(unused_id)
		var rejected := rejected_id != 0 and not is_instance_id_valid(rejected_id)
		var outside: bool = Engine.get_meta(&"icon_handoff_outside_refused", false)
		var selected := false
		if checked_dock:
			if round_ == 0:
				var icon := dock.get_dock_icon() as GradientTexture2D
				var active_references := icon.get_reference_count() if icon != null else 0
				print("EDITOR_ICON_NATIVE_REFS round=", round_, " count=", active_references)
				# Count the same dock and probe-held references as in the native .NET control.
				no_author_lease = active_references == 4
				selected = (icon != null and icon.get_instance_id() == selected_id
				and icon.get_width() == 37 and icon.get_height() == 19)
			else:
				selected = selected_id == 0 and dock.get_dock_icon() == null
				no_author_lease = selected
		EditorInterface.set_plugin_enabled(ADDON, false)
		await frames(6)
		var unlisted := EditorInterface.get_dock_by_name(SCREEN) == null
		# beta3 detaches the editor-created legacy dock. Free only this fixture's
		# unlisted, parentless dock once the plugin's own child has left.
		if checked_dock and unlisted and is_instance_valid(dock) and dock.get_parent() == null and not is_instance_valid(label):
			dock.free()
		await frames(8)
		var cleanup := (unlisted and not is_instance_valid(label) and not is_instance_valid(dock)
			and (selected_id == 0 or not is_instance_id_valid(selected_id)) and not is_instance_id_valid(unused_id))
		var ok := selected and unused and rejected and outside and no_author_lease and cleanup
		print("CSHARP_EDITOR_ICON_HANDOFF_ROUND round=", round_, " dock=", checked_dock, " selected=", selected,
			" unused=", unused, " rejected=", rejected, " outside=", outside, " handed_off=", no_author_lease,
			" cleanup=", cleanup)
		failures += int(not ok)
	for key in [&"icon_handoff_round", &"icon_handoff_selected_id", &"icon_handoff_unused_id",
		&"icon_handoff_rejected_id", &"icon_handoff_outside_refused"]:
		Engine.remove_meta(key)
	print("CSHARP_EDITOR_ICON_HANDOFF_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)
