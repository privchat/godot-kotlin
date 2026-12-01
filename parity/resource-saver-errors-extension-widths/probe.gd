extends SceneTree

const WRAP := 4294967296
const UID_VALUE := (1 << 51) + 19
const RESOURCE_NAME := "stored α"


func _initialize() -> void:
	_probe.call_deferred()


func _probe() -> void:
	var script := load("res://scripts/kotlin_resource_saver_errors.kt") as Script
	var saver := script.new() as ResourceFormatSaver if script and script.can_instantiate() else null
	if saver == null:
		print("RESOURCE_SAVER_ERROR_ENUM_RESULT unavailable")
		quit(1)
		return
	var path := "user://saver-error-width-%s.kerrprobe" % OS.get_process_id()
	var resource := Resource.new()
	resource.resource_name = RESOURCE_NAME
	ResourceSaver.add_resource_format_saver(saver)
	var csharp := "--csharp" in OS.get_cmdline_user_args()
	var stock := _observe(saver, resource, path, OK) == [OK, OK, true]
	var exact := true
	for legal in [ERR_UNAVAILABLE, ERR_BUSY, ERR_PRINTER_ON_FIRE]:
		exact = _observe(saver, resource, path, legal) == [legal, legal, true] and exact
	var refusals: Array[bool] = []
	if not csharp:
		for invalid in [WRAP, -WRAP, WRAP + ERR_BUSY, -1, ERR_PRINTER_ON_FIRE + 1]:
			var observed := _observe(saver, resource, path, invalid)
			refusals.append(observed[0] == FAILED and observed[2])
			refusals.append(observed[1] == FAILED and observed[2])
	var recovered := _observe(saver, resource, path, OK) == [OK, OK, true]
	ResourceSaver.remove_resource_format_saver(saver)
	var unregistered := ResourceSaver.save(resource, path) != OK and ResourceSaver.set_uid(path, UID_VALUE) != OK
	var witness: WeakRef = weakref(saver)
	saver = null
	resource = null
	if csharp:
		var gc := Node.new()
		gc.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _frame in range(3):
			gc.call("CollectWrappers")
			await process_frame
		gc.free()
	await process_frame
	var released := witness.get_ref() == null and DirAccess.remove_absolute(path) == OK
	print("RESOURCE_SAVER_ERROR_ENUM_SHARED stock=", stock, " exact=", exact, " recovered=", recovered,
		" unregistered=", unregistered, " released=", released)
	print("RESOURCE_SAVER_ERROR_ENUM_REFUSALS ", "typed" if csharp else str(refusals))
	var passed := stock and exact and recovered and unregistered and released and (csharp or refusals.count(true) == 10)
	print("RESOURCE_SAVER_ERROR_ENUM_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)


func _observe(saver: ResourceFormatSaver, resource: Resource, path: String, reply: int) -> Array:
	saver.call("configure_saver_reply", reply)
	var save: int = ResourceSaver.save(resource, path)
	var traced: bool = saver.call("saver_trace") == "save:%s:0" % RESOURCE_NAME
	saver.call("configure_saver_reply", reply)
	var uid: int = ResourceSaver.set_uid(path, UID_VALUE)
	traced = traced and saver.call("saver_trace") == "uid:%s" % UID_VALUE
	return [save, uid, traced and FileAccess.get_file_as_string(path) == RESOURCE_NAME]
