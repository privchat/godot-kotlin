extends SceneTree

const PRIMARY := "res://scripts/kotlin_loader_error_domain.kt"
const FALLBACK := "res://scripts/kotlin_loader_error_fallback.kt"
const MODES := ["success", "legal", "typed", "unsigned", "wide", "negative", "invalid",
	"numericzero", "text", "float", "wrongobject", "nil"]

func _initialize() -> void:
	_probe.call_deferred()

func _loader(path: String) -> ResourceFormatLoader:
	var script := load(path) as Script
	if script == null or not script.can_instantiate():
		return null
	var loader := ResourceFormatLoader.new()
	loader.set_script(script)
	return loader

func _threaded(mode: String, subthreads: bool) -> Array:
	var path := "res://%s-%s.kerror" % [mode, str(subthreads)]
	var requested := ResourceLoader.load_threaded_request(path, "Resource", subthreads, ResourceLoader.CACHE_MODE_IGNORE)
	if requested != OK:
		return [requested, ResourceLoader.THREAD_LOAD_INVALID_RESOURCE, ""]
	var status := ResourceLoader.load_threaded_get_status(path)
	var expires := Time.get_ticks_msec() + 5000
	while status == ResourceLoader.THREAD_LOAD_IN_PROGRESS and Time.get_ticks_msec() < expires:
		await process_frame
		status = ResourceLoader.load_threaded_get_status(path)
	if status == ResourceLoader.THREAD_LOAD_IN_PROGRESS:
		return [requested, status, ""]
	var result := ResourceLoader.load_threaded_get(path)
	return [requested, status, result.resource_name if result != null else ""]

func _probe() -> void:
	var loader := _loader(PRIMARY)
	var replacement := _loader(FALLBACK)
	if loader == null or replacement == null:
		print("RESOURCE_LOADER_ERROR_RESULT failures=1 mounted=false")
		quit(1)
		return
	var original := loader.get_reference_count()
	var loader_id := loader.get_instance_id()
	var replacement_id := replacement.get_instance_id()
	ResourceLoader.add_resource_format_loader(loader, true)
	var held := loader.get_reference_count() == original + 1
	var failures := 0
	for mode: String in MODES:
		var expected_status := ResourceLoader.THREAD_LOAD_LOADED if mode == "success" else ResourceLoader.THREAD_LOAD_FAILED
		var expected_name := "authored resource" if mode == "success" else ""
		var threaded: Array = await _threaded(mode, false)
		var subthreads: Array = await _threaded(mode, true)
		var direct_pass := true
		var direct_value: Variant = "unchecked"
		if mode != "success" and mode != "typed":
			direct_value = loader.call("_load", "res://%s-direct.kerror" % mode, "", false, ResourceLoader.CACHE_MODE_IGNORE)
			var expected := ERR_INVALID_DATA if mode == "legal" else FAILED
			direct_pass = direct_value is int and direct_value == expected
		var passed := (threaded == [OK, expected_status, expected_name]
			and subthreads == [OK, expected_status, expected_name] and direct_pass)
		if not passed:
			failures += 1
		print("RESOURCE_LOADER_ERROR_CASE mode=", mode, " thread=", threaded, " subthread=", subthreads,
			" direct=", direct_value, " passed=", passed)
	ResourceLoader.add_resource_format_loader(replacement)
	var fallback := ResourceLoader.load("res://wide-fallback-sync.kerror", "Resource", ResourceLoader.CACHE_MODE_IGNORE)
	var fallback_async: Array = await _threaded("wide-fallback", true)
	var fallback_good := fallback != null and fallback.resource_name == "fallback resource" \
		and fallback_async == [OK, ResourceLoader.THREAD_LOAD_LOADED, "fallback resource"]
	fallback = null
	ResourceLoader.remove_resource_format_loader(replacement)
	ResourceLoader.remove_resource_format_loader(loader)
	var unregistered := loader.get_reference_count() == original and not ResourceLoader.exists("res://success-unregistered.kerror")
	var unaffected: Variant = loader.call("kotlin_plain_reply")
	loader = null
	replacement = null
	await process_frame
	var released := not is_instance_id_valid(loader_id) and not is_instance_id_valid(replacement_id)
	if not held or not fallback_good or not unregistered or not released or unaffected != 4294967296:
		failures += 1
	print("RESOURCE_LOADER_ERROR_RESULT failures=", failures, " held=", held, " fallback=", fallback_good,
		" unregistered=", unregistered, " unaffected=", unaffected == 4294967296, " released=", released)
	quit(0 if failures == 0 else 1)
