@tool
extends EditorPlugin


func _enter_tree() -> void:
	_probe.call_deferred()


func _hints(controller: XRController3D, name: String) -> PackedStringArray:
	for item: Dictionary in controller.get_property_list():
		if item.name == name:
			return String(item.hint_string).split(",", false)
	return PackedStringArray()


func _probe() -> void:
	var controller := XRController3D.new()
	controller.tracker = &"parity_hand"
	var before := not _hints(controller, "tracker").has("parity_hand") and not _hints(controller, "pose").has("parity_grip")
	var extension := XRInterfaceExtension.new()
	var script: Script = load("@SCRIPT@")
	extension.set_script(script)
	var reference := weakref(extension)
	XRServer.add_interface(extension)
	var trackers := _hints(controller, "tracker")
	var poses := _hints(controller, "pose")
	var tracker_hints := trackers.count("parity_head") == 1 and trackers.has("parity_hand")
	var pose_hints := poses.has("parity_grip") and poses.has("parity_aim")
	controller.tracker = &"parity_other"
	var input := not _hints(controller, "pose").has("parity_grip")
	var collector := "res://scripts/BuildProfileLifetime.cs"
	var native_results := true
	if not ResourceLoader.exists(collector):
		native_results = typeof(extension.call("_get_suggested_tracker_names")) == TYPE_PACKED_STRING_ARRAY
		native_results = typeof(extension.call("_get_suggested_pose_names", &"parity_hand")) == TYPE_PACKED_STRING_ARRAY and native_results
		var matching := 0
		for entry: Dictionary in script.get_script_method_list():
			if entry.name in ["_get_suggested_tracker_names", "_get_suggested_pose_names"]:
				matching += 1 if entry["return"]["type"] == TYPE_PACKED_STRING_ARRAY else 0
		native_results = matching == 2 and native_results
	XRServer.remove_interface(extension)
	extension = null
	controller.tracker = &"parity_hand"
	var removed := not _hints(controller, "tracker").has("parity_hand") and not _hints(controller, "pose").has("parity_grip")
	controller.free()
	if ResourceLoader.exists(collector):
		var lifetime := Node.new()
		lifetime.set_script(load(collector))
		for _i in range(3):
			lifetime.call("CollectWrappers")
			await get_tree().process_frame
		lifetime.free()
	await get_tree().process_frame
	var released := reference.get_ref() == null
	# The plugin starts during project discovery. Quitting mid-scan aborts the editor worker.
	var filesystem := EditorInterface.get_resource_filesystem()
	var quiet_frames := 0
	var deadline := Time.get_ticks_msec() + 12000
	while quiet_frames < 120 and Time.get_ticks_msec() < deadline:
		await get_tree().process_frame
		quiet_frames = 0 if filesystem.is_scanning() else quiet_frames + 1
	if quiet_frames < 120:
		push_error("XR suggestions probe timed out waiting for the editor file scan")
		get_tree().quit(1)
		return
	print("CSHARP_XR_SUGGESTIONS before=", before, " trackers=", tracker_hints, " poses=", pose_hints,
		" tracker_input=", input, " removed=", removed, " released=", released, " native=", native_results)
	get_tree().quit(0 if before and tracker_hints and pose_hints and input and removed and released and native_results else 1)
