@tool
extends EditorPlugin

const ADDON := "editor_main_screen_parity"
const SCREEN := "KotlinMain"
const CONTROL := "KotlinMainScreen"
const EVENTS := &"kotlin_main_events"


func _ready() -> void:
	call_deferred("_probe")


func _label() -> Label:
	return get_editor_interface().get_base_control().find_child(CONTROL, true, false) as Label


func _frames(count: int) -> void:
	for frame in count:
		await get_tree().process_frame


func _ordered(events: PackedStringArray, expected: Array[String]) -> bool:
	var previous := -1
	for event in expected:
		previous = events.find(event, previous + 1)
		if previous == -1:
			return false
	return true


func _probe() -> void:
	var editor := get_editor_interface()
	await _frames(10)
	editor.set_main_screen_editor("2D")
	Engine.set_meta(EVENTS, "")
	var failures := 0
	for round_ in 2:
		editor.set_plugin_enabled(ADDON, true)
		await _frames(5)
		var label := _label()
		var mounted := editor.is_plugin_enabled(ADDON) and is_instance_valid(label)
		var dock := label.get_parent() as EditorDock if mounted else null
		var registered_dock := dock != null and editor.get_dock_by_name(SCREEN) == dock
		var starts_hidden := mounted and not label.is_visible_in_tree()
		editor.set_main_screen_editor(SCREEN)
		await _frames(3)
		var selected := mounted and label.is_visible_in_tree()
		editor.set_main_screen_editor("2D")
		await _frames(3)
		var hidden := mounted and not label.is_visible_in_tree()
		editor.set_main_screen_editor(SCREEN)
		await _frames(3)
		var selected_again := mounted and label.is_visible_in_tree()
		editor.set_main_screen_editor("2D")
		await _frames(3)
		editor.set_plugin_enabled(ADDON, false)
		await _frames(5)
		var removed := not is_instance_valid(label) and _label() == null and not editor.is_plugin_enabled(ADDON)
		var unlisted := editor.get_dock_by_name(SCREEN) == null
		# beta3 can leave the editor-created legacy dock alive after detaching it.
		# Only free the exact dock created by our fixture, after it leaves the manager
		# and the scene tree and the plugin's custom child has already been freed.
		if removed and registered_dock and unlisted and is_instance_valid(dock) and dock.get_parent() == null:
			dock.free()
		var dock_released := registered_dock and unlisted and not is_instance_valid(dock)
		var event_text := str(Engine.get_meta(EVENTS))
		var events := event_text.split(";", false)
		var callbacks := not events.is_empty() and events[0] == "enter" and events[-1] == "exit" and events.has("icon") and events.has("visible:false")
		callbacks = callbacks and _ordered(events, ["enable", "screen:" + SCREEN, "screen:2D", "screen:" + SCREEN,
			"screen:2D", "disable", "exit"])
		editor.set_main_screen_editor("Script")
		editor.set_main_screen_editor("2D")
		await _frames(3)
		var inactive := str(Engine.get_meta(EVENTS)) == event_text
		print("EDITOR_MAIN_SCREEN_EVENTS round=%d %s" % [round_, event_text])
		print("CSHARP_EDITOR_MAIN_SCREEN_ROUND round=%d mounted=%s dock=%s starts_hidden=%s selected=%s hidden=%s selected_again=%s removed=%s callbacks=%s inactive=%s dock_released=%s" % [
			round_, mounted, registered_dock, starts_hidden, selected, hidden, selected_again, removed, callbacks, inactive, dock_released])
		if not (mounted and registered_dock and starts_hidden and selected and hidden and selected_again and removed
				and callbacks and inactive and dock_released):
			failures += 1
		Engine.set_meta(EVENTS, "")
	Engine.remove_meta(EVENTS)
	print("CSHARP_EDITOR_MAIN_SCREEN_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)
