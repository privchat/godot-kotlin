extends Node

const SCRIPT := "res://scripts/kotlin_resource_loader.kt"
const PATH := "res://fixture.kres"
const VALID_ERROR := "res://valid_error_probe.kres"
const INVALID_TAG := "res://invalid_handoff_probe.kres"
const WORKER_TAG := "res://worker_handoff_probe.kres"


class FallbackLoader extends ResourceFormatLoader:
	func _recognize_path(path: String, _type: StringName) -> bool:
		return path in [VALID_ERROR, INVALID_TAG, WORKER_TAG]

	func _load(_path: String, _original_path: String, _use_sub_threads: bool, _cache_mode: int) -> Variant:
		var resource := Resource.new()
		resource.resource_name = "fallback"
		return resource

func _ready() -> void:
	var script: Script = load(SCRIPT)
	if script == null or not script.can_instantiate() or DisplayServer.get_name() != "headless":
		print("RESOURCE_LOAD_HANDOFF available=false")
		get_tree().quit(1)
		return
	var loader := ResourceFormatLoader.new()
	loader.set_script(script)
	var regular_count := loader.get_reference_count()
	ResourceLoader.add_resource_format_loader(loader, true)
	var ids: Array[int] = []
	var contents := true
	for i in range(6):
		var fresh := ResourceLoader.load(PATH, "Resource", ResourceLoader.CACHE_MODE_IGNORE)
		contents = contents and fresh != null and fresh.resource_name == ("kotlin-loaded-%d" % (i + 1))
		if fresh != null:
			var id := fresh.get_instance_id()
			contents = contents and not ids.has(id) and not ResourceLoader.has_cached(PATH)
			ids.append(id)
		fresh = null
	var cached := ResourceLoader.load(PATH, "Resource", ResourceLoader.CACHE_MODE_REUSE)
	var same := ResourceLoader.load(PATH, "Resource", ResourceLoader.CACHE_MODE_REUSE)
	var cache_reused := cached != null and same == cached and ResourceLoader.has_cached(PATH)
	if cached != null:
		ids.append(cached.get_instance_id())
	cached = null
	same = null
	for frame in range(12):
		await get_tree().process_frame
	var live := _count_live(ids)
	var loader_held := loader.get_reference_count() == regular_count + 1
	var cache_released := not ResourceLoader.has_cached(PATH)
	var scoped := true
	var worker_id := 0
	if loader.has_method(&"valid_error_control") or loader.has_method(&"kotlin_handoff_witness"):
		var fallback := FallbackLoader.new()
		ResourceLoader.add_resource_format_loader(fallback)
		var error_result := ResourceLoader.load(VALID_ERROR, "Resource", ResourceLoader.CACHE_MODE_IGNORE)
		var valid_error := error_result != null and error_result.resource_name == "fallback"
		error_result = null
		scoped = valid_error
		print("RESOURCE_LOAD_SCOPE error_fallback=", valid_error)
		if loader.has_method(&"kotlin_handoff_witness"):
			var rejection := ResourceLoader.load(INVALID_TAG, "Resource", ResourceLoader.CACHE_MODE_IGNORE)
			var wrong_type: Array = loader.call(&"kotlin_handoff_witness")
			var invalid_released: bool = rejection != null and rejection.resource_name == "fallback" \
				and wrong_type[0] != 0 and wrong_type[1] == 0 and not is_instance_id_valid(wrong_type[0])
			rejection = null
			var worker_result: Resource = await _threaded(WORKER_TAG)
			var worker: Array = loader.call(&"kotlin_handoff_witness")
			worker_id = worker[0]
			var worker_retained: bool = worker_result != null and worker_result.resource_name == "fallback" and worker[1] == 1 \
				and worker_id != 0 and is_instance_id_valid(worker_id)
			worker_result = null
			scoped = scoped and invalid_released and worker_retained
			print("RESOURCE_LOAD_SCOPE invalid_released=", invalid_released, " worker_lease_retained=", worker_retained)
		ResourceLoader.remove_resource_format_loader(fallback)
	ResourceLoader.remove_resource_format_loader(loader)
	var unregistered := loader.get_reference_count() == regular_count
	loader.set_script(null)
	loader = null
	for frame in range(4):
		await get_tree().process_frame
	var after_dispose := _count_live(ids)
	if worker_id != 0:
		var worker_released := not is_instance_id_valid(worker_id)
		scoped = scoped and worker_released
		print("RESOURCE_LOAD_SCOPE worker_unmount_released=", worker_released)
	print("RESOURCE_LOAD_HANDOFF contents=", contents, " count=", ids.size(), " live=", live,
		" loader_held=", loader_held, " cache_reused=", cache_reused, " cache_released=", cache_released,
		" unregistered=", unregistered, " after_dispose=", after_dispose)
	var passed := scoped and contents and ids.size() == 7 and live == 0 and loader_held and cache_reused and cache_released \
		and unregistered and after_dispose == 0
	print("RESOURCE_LOAD_HANDOFF_RESULT failures=", 0 if passed else 1)
	get_tree().quit(0 if passed else 1)

func _count_live(ids: Array[int]) -> int:
	var count := 0
	for id in ids:
		if is_instance_id_valid(id):
			count += 1
	return count


func _threaded(path: String) -> Resource:
	if ResourceLoader.load_threaded_request(path, "Resource", true, ResourceLoader.CACHE_MODE_IGNORE) != OK:
		return null
	var expires := Time.get_ticks_msec() + 5000
	var status := ResourceLoader.load_threaded_get_status(path)
	while status == ResourceLoader.THREAD_LOAD_IN_PROGRESS and Time.get_ticks_msec() < expires:
		await get_tree().process_frame
		status = ResourceLoader.load_threaded_get_status(path)
	if status != ResourceLoader.THREAD_LOAD_LOADED:
		return null
	return ResourceLoader.load_threaded_get(path)
