@tool
extends EditorPlugin

const PREFIX = "CSHARP_EDITOR_DOCK_RELOCATION_"
const NAME = "Relocation152"
const CONTENT = "Retained Across Slots"
const LEFT = EditorDock.DOCK_SLOT_LEFT_UL
const RIGHT = EditorDock.DOCK_SLOT_RIGHT_UL
const BOTTOM = EditorDock.DOCK_SLOT_BOTTOM
const MAIN_SCREEN = EditorDock.DOCK_SLOT_MAIN_SCREEN
const SUPPORTED = EditorDock.DOCK_LAYOUT_VERTICAL | EditorDock.DOCK_LAYOUT_HORIZONTAL | EditorDock.DOCK_LAYOUT_MAIN_SCREEN


func _enter_tree() -> void:
	_run.call_deferred()


func _make(title: String, script: Script) -> EditorDock:
	var dock := EditorDock.new()
	dock.set_script(script)
	dock.title = title
	dock.layout_key = title
	dock.available_layouts = SUPPORTED
	var content := Label.new()
	content.name = "Payload152"
	content.text = CONTENT
	dock.add_child(content)
	return dock


func _native_layout(slot: int) -> bool:
	var path := EditorInterface.get_editor_paths().get_project_settings_dir().path_join("editor_layout.cfg")
	for frame in range(180):
		await get_tree().process_frame
		var cfg := ConfigFile.new()
		if cfg.load(path) != OK:
			continue
		var count := 0
		for index in range(EditorDock.DOCK_SLOT_MAX):
			var names: String = cfg.get_value("docks", "dock_%d" % (index + 1), "")
			if NAME in names.split(",", false):
				if index != slot:
					count = -1
					break
				count += 1
		if count == 1:
			return cfg.save("res://relocation_%d.cfg" % slot) == OK
	return false


func _run() -> void:
	for frame in range(15):
		await get_tree().process_frame
	var script := load("@SCRIPT@") as Script
	var host_script := load("res://scripts/@HOST@") as Script
	if script == null or host_script == null:
		_end("mounted=false")
		return

	var raw := _make("RawRelocation152", script)
	raw.default_slot = LEFT
	add_dock(raw)
	var raw_parent := raw.get_parent()
	var raw_before: String = raw.call("native_trail")
	remove_dock(raw)
	raw.default_slot = RIGHT
	add_dock(raw)
	var raw_after: String = raw.call("native_trail")
	var legacy: bool = raw.get_parent() != null and raw.get_parent() != raw_parent \
		and raw_before == "0:1" and raw_after == raw_before
	remove_dock(raw)
	raw.free()

	var host := EditorPlugin.new()
	host.set_script(host_script)
	add_child(host)
	var dock := _make(NAME, script)
	var dock_id := dock.get_instance_id()
	var content := dock.get_node("Payload152") as Label
	var content_id := content.get_instance_id()
	var mounted: bool = host.call("mount_one", dock, LEFT) and dock.get_parent() != null \
		and EditorInterface.get_dock_by_name(NAME) == dock and dock.call("native_trail") == "0:1"
	if not mounted:
		if dock.get_parent() == null:
			dock.free()
		host.free()
		_end("mounted=false")
		return

	var left_parent := dock.get_parent()
	var duplicate := _make(NAME, script)
	var duplicate_refused: bool = not host.call("mount_one", duplicate, RIGHT) and duplicate.get_parent() == null
	duplicate.free()
	dock.available_layouts = EditorDock.DOCK_LAYOUT_VERTICAL
	var invalid: bool = not host.call("move_one", EditorDock.DOCK_SLOT_NONE) \
		and not host.call("move_one", EditorDock.DOCK_SLOT_MAX) and not host.call("move_one", BOTTOM) \
		and dock.get_parent() == left_parent and dock.default_slot == LEFT \
		and dock.call("native_trail") == "0:1" and host.call("managed_trail") == ""
	dock.available_layouts = SUPPORTED

	var lateral: bool = host.call("move_one", RIGHT) and dock.get_parent() != left_parent \
		and host.call("managed_trail") == "4:1" and dock.call("native_trail") == "0:1"
	var no_op: bool = host.call("move_one", RIGHT) and host.call("managed_trail") == "4:1"
	var right_config := await _native_layout(RIGHT)
	var right_parent := dock.get_parent()
	dock.close()
	var closed_slot: bool = dock.get_parent() != right_parent and not host.call("move_one", BOTTOM) \
		and host.call("managed_trail") == "4:1"
	dock.open()
	closed_slot = closed_slot and dock.get_parent() == right_parent and dock.call("native_trail") == "0:1"
	var bottom: bool = host.call("move_one", BOTTOM) and dock.get_parent() != right_parent \
		and dock.call("native_trail") == "0:1,8:2"
	var bottom_config := await _native_layout(BOTTOM)
	var bottom_parent := dock.get_parent()
	var main: bool = host.call("move_one", MAIN_SCREEN) and dock.get_parent() != bottom_parent \
		and dock.call("native_trail") == "0:1,8:2,11:8" and host.call("managed_trail") == "4:1,8:2,11:8"
	var main_config := await _native_layout(MAIN_SCREEN)

	var registered := EditorInterface.get_dock_by_name(NAME)
	var retained: bool = registered != null and registered.get_instance_id() == dock_id \
		and dock.get_node("Payload152").get_instance_id() == content_id and content.text == CONTENT
	var guarded: bool = host.call("guarded_close")
	print(PREFIX + "EVENTS raw_before=%s raw_after=%s native=%s managed=%s" % [
		raw_before, raw_after, dock.call("native_trail"), host.call("managed_trail"),
	])
	var host_id := host.get_instance_id()
	var closed: bool = host.call("close_one") and not host.call("close_one") and not host.call("move_one", LEFT)
	host.free()
	var cleanup := not is_instance_id_valid(host_id) and not is_instance_id_valid(dock_id) \
		and not is_instance_id_valid(content_id) and EditorInterface.get_dock_by_name(NAME) == null
	var flags := [legacy, mounted, duplicate_refused, invalid, lateral, no_op, bottom, main, retained,
		right_config and bottom_config and main_config, closed_slot, guarded, closed, cleanup]
	_end("legacy=%s mounted=%s duplicate=%s invalid=%s lateral=%s no_op=%s bottom=%s main=%s retained=%s saved=%s closed_slot=%s guarded=%s closed=%s cleanup=%s" % flags)


func _end(report: String) -> void:
	var failures := int("false" in report)
	print(PREFIX + "LAYOUT " + report)
	print(PREFIX + "RESULT failures=%d" % failures)
	get_tree().quit(failures)
