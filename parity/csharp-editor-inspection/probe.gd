@tool
extends EditorPlugin

const ADDON := "editor_inspection_parity"
const EVENTS := &"parity_inspection_events"
const HANDLES := &"parity_inspection_handles"
const TARGET := &"parity_inspection_id"


func _ready() -> void:
	call_deferred("_probe")


func _frames(count: int) -> void:
	for frame in count:
		await get_tree().process_frame


func _resource(tag: String) -> Resource:
	var resource := Resource.new()
	resource.resource_name = "ParityInspect:" + tag
	return resource


func _probe() -> void:
	var editor := get_editor_interface()
	await _frames(10)
	var failures := 0
	for round_ in 2:
		var inspector_only := _resource("A")
		var first := _resource("A")
		var second := _resource("B")
		var rejected := _resource("refused")
		Engine.set_meta(EVENTS, "")
		Engine.set_meta(HANDLES, "")
		Engine.set_meta(TARGET, 0)
		editor.set_plugin_enabled(ADDON, true)
		await _frames(5)
		editor.inspect_object(inspector_only, "", true)
		await _frames(3)
		# The existing history entry keeps its inspector-only mode for the same object.
		editor.inspect_object(inspector_only, "", false)
		await _frames(3)
		var bypassed: bool = Engine.get_meta(EVENTS) == "" and Engine.get_meta(HANDLES) == ""
		editor.inspect_object(first, "", false)
		await _frames(3)
		var edited: bool = Engine.get_meta(TARGET) == first.get_instance_id()
		editor.inspect_object(second, "", false)
		await _frames(3)
		var replaced: bool = Engine.get_meta(TARGET) == second.get_instance_id()
		editor.inspect_object(rejected, "", false)
		await _frames(3)
		var events := String(Engine.get_meta(EVENTS))
		var handled := String(Engine.get_meta(HANDLES)).split(";")
		var refused := not events.contains("edit:refused") and handled.has("refused")
		var cleared: bool = Engine.get_meta(TARGET) == 0 and events == "edit:A;show:true;edit:none;show:false;edit:B;show:true;edit:none;show:false"
		editor.set_plugin_enabled(ADDON, false)
		await _frames(3)
		Engine.set_meta(HANDLES, "")
		editor.inspect_object(first, "", false)
		await _frames(3)
		var inactive: bool = Engine.get_meta(EVENTS) == events + ";show:false" and Engine.get_meta(HANDLES) == ""
		print("EDITOR_INSPECTION_EVENTS round=%d %s" % [round_, events])
		print("CSHARP_EDITOR_INSPECTION_ROUND round=%d bypassed=%s edited=%s replaced=%s refused=%s cleared=%s inactive=%s" % [
			round_, bypassed, edited, replaced, refused, cleared, inactive])
		if not (bypassed and edited and replaced and refused and cleared and inactive):
			failures += 1
		editor.inspect_object(null)
	for key in [EVENTS, HANDLES, TARGET]:
		Engine.remove_meta(key)
	var filesystem := EditorInterface.get_resource_filesystem()
	var quiet_frames := 0
	var deadline := Time.get_ticks_msec() + 12000
	while quiet_frames < 120 and Time.get_ticks_msec() < deadline:
		await get_tree().process_frame
		quiet_frames = 0 if filesystem.is_scanning() else quiet_frames + 1
	if quiet_frames != 120:
		failures += 1
	print("CSHARP_EDITOR_INSPECTION_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)
