@tool
extends EditorPlugin

const OWNER := "res://dependency_owner.kres"
const DEPENDENCY := "res://loader_dependency.tres"

func _enter_tree() -> void:
	_run.call_deferred()

func _run() -> void:
	var f := FileAccess.open(OWNER, FileAccess.WRITE)
	f.store_string(DEPENDENCY)
	f.close()
	var before := not ResourceLoader.get_recognized_extensions_for_type("Resource").has("kres")
	var loader := ResourceFormatLoader.new()
	var script: Script = load("@SCRIPT@")
	loader.set_script(script)
	var reference := weakref(loader)
	ResourceLoader.add_resource_format_loader(loader, true)
	var extensions := ResourceLoader.get_recognized_extensions_for_type("Resource").has("kres")
	var dependencies := ResourceLoader.get_dependencies(OWNER) == PackedStringArray([DEPENDENCY])
	var unknown := ResourceLoader.get_dependencies("res://other.unhandled_loader_probe").is_empty()
	var helper := "res://scripts/BuildProfileLifetime.cs"
	var native := true
	if not ResourceLoader.exists(helper):
		native = typeof(loader.call("_get_recognized_extensions")) == TYPE_PACKED_STRING_ARRAY
		native = typeof(loader.call("_get_dependencies", OWNER, true)) == TYPE_PACKED_STRING_ARRAY and native
		var classes: Variant = loader.call("_get_classes_used", "res://profile_class_witness.kres")
		var empty: Variant = loader.call("_get_classes_used", "res://other.unhandled_loader_probe")
		native = typeof(classes) == TYPE_PACKED_STRING_ARRAY and classes == PackedStringArray(["Gradient", "Curve"]) and native
		native = typeof(empty) == TYPE_PACKED_STRING_ARRAY and empty.is_empty() and native
		var count := 0
		for row: Dictionary in script.get_script_method_list():
			if row.name in ["_get_recognized_extensions", "_get_dependencies", "_get_classes_used"]:
				count += 1 if row["return"]["type"] == TYPE_PACKED_STRING_ARRAY else 0
		native = count == 3 and native
	ResourceLoader.remove_resource_format_loader(loader)
	loader = null
	var detached := not ResourceLoader.get_recognized_extensions_for_type("Resource").has("kres") and ResourceLoader.get_dependencies(OWNER).is_empty()
	if ResourceLoader.exists(helper):
		var lifetime := Node.new()
		lifetime.set_script(load(helper))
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
		push_error("Loader probe timed out waiting for the editor file scan")
		get_tree().quit(1)
		return
	print("CSHARP_LOADER_PACKING before=", before, " extensions=", extensions, " dependencies=", dependencies,
		" unknown=", unknown, " detached=", detached, " released=", released, " native=", native)
	get_tree().quit(0 if before and extensions and dependencies and unknown and detached and released and native else 1)
