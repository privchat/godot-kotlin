@tool
extends EditorPlugin

class WorkerGenerator extends EditorResourcePreviewGenerator:
	var entered: Semaphore
	var release: Semaphore
	var hits := 0
	var off_main := true
	var empty_preview := false
	var texture_size := Vector2i(8, 4)

	func _handles(type: String) -> bool:
		return type == "Resource"

	func _generate(_resource: Resource, _size: Vector2i, _metadata: Dictionary) -> Texture2D:
		hits += 1
		off_main = off_main and not Thread.is_main_thread()
		if entered:
			entered.post()
			release.wait()
		if empty_preview:
			return null
		var image := Image.create_empty(texture_size.x, texture_size.y, false, Image.FORMAT_RGBA8)
		image.fill(Color.CORNFLOWER_BLUE)
		return ImageTexture.create_from_image(image)

	func _generate_from_path(_path: String, _size: Vector2i, _metadata: Dictionary) -> Texture2D:
		hits += 1
		off_main = off_main and not Thread.is_main_thread()
		return null

class Reentry extends RefCounted:
	var called := Semaphore.new()
	var resource: Resource
	var path: String
	var service: EditorResourcePreview
	var hit := false
	var hit_off_main := false

	func request() -> void:
		if resource != null:
			service.queue_edited_resource_preview(resource, self, &"_receive", null)
		else:
			service.queue_resource_preview(path, self, &"_receive", null)
		called.post()

	func _receive(key: String, _texture: Texture2D, _small: Texture2D, _data: Variant) -> void:
		hit = key == path
		hit_off_main = not Thread.is_main_thread()

var _service: EditorResourcePreview
var _received: Dictionary
var _failure := false
var _hot_resource: Resource
var _hot_path := "res://preview-file.tres"
var _reentries: Array[Thread]
var _warm_on_main := true
var _warm_unlocked := true
var _warm_deliveries := 0

func _enter_tree() -> void:
	_run.call_deferred()

func _run() -> void:
	_service = get_editor_interface().get_resource_previewer()
	var first := WorkerGenerator.new()
	first.entered = Semaphore.new()
	first.release = Semaphore.new()
	_service.add_preview_generator(first)
	var first_resource := Resource.new()
	var first_key := "ID:" + str(first_resource.get_instance_id())
	_service.queue_edited_resource_preview(first_resource, self, &"_receive_cold", null)
	if not await _entered(first.entered):
		first.release.post()
		_expect(false, "worker generator did not enter")
		get_tree().quit(1)
		return

	var released := weakref(first)
	var release := first.release
	_service.remove_preview_generator(first)
	first = null
	_expect(released.get_ref() != null, "active call did not retain removed generator")

	var next := WorkerGenerator.new()
	for i in 32:
		_service.add_preview_generator(next)
		_service.remove_preview_generator(next)
	_service.add_preview_generator(next)
	_hot_resource = Resource.new()
	var next_key := "ID:" + str(_hot_resource.get_instance_id())
	_service.queue_edited_resource_preview(_hot_resource, self, &"_receive_cold", null)
	release.post()

	var deadline := Time.get_ticks_msec() + 3000
	while (not _received.has(first_key) or not _received.has(next_key)) and Time.get_ticks_msec() < deadline:
		await get_tree().process_frame
	_expect(_received.get(first_key) == [true, Vector2i(8, 4)], "first cold delivery is not a texture on the main thread")
	_expect(_received.get(next_key) == [true, Vector2i(8, 4)], "second cold delivery is not a texture on the main thread")
	_expect(released.get_ref() == null and next.hits == 1 and next.off_main, "removed lifetime or worker dispatch mismatch")
	print("PREVIEW_WORKER_COLD removed_released=", released.get_ref() == null, " replacements=32 calls=", next.hits, " off_main=", next.off_main)

	_service.queue_edited_resource_preview(_hot_resource, self, &"_receive_warm", null)
	_expect(_warm_deliveries == 1, "edited hot cache was not synchronous")
	_join_reentries()
	if _failure:
		get_tree().quit(1)
		return

	_expect(ResourceSaver.save(Resource.new(), _hot_path) == OK, "file fixture could not be written")
	_service.queue_resource_preview(_hot_path, self, &"_receive_cold", null)
	deadline = Time.get_ticks_msec() + 3000
	while not _received.has(_hot_path) and Time.get_ticks_msec() < deadline:
		await get_tree().process_frame
	_expect(_received.get(_hot_path) == [true, Vector2i.ZERO], "file cold null preview was not delivered on main")
	_expect(next.hits == 2 and next.off_main, "file generation callback did not run on worker")
	_service.queue_resource_preview(_hot_path, self, &"_receive_warm", null)
	_expect(_warm_deliveries == 2, "file hot cache was not synchronous")
	_join_reentries()
	print("PREVIEW_WORKER_HOT calls=", _warm_deliveries, " main=", _warm_on_main, " unlocked=", _warm_unlocked)
	_service.remove_preview_generator(next)

	var decline := WorkerGenerator.new()
	decline.entered = Semaphore.new()
	decline.release = Semaphore.new()
	decline.empty_preview = true
	var skipped := WorkerGenerator.new()
	_service.add_preview_generator(decline)
	_service.add_preview_generator(skipped)
	var declined_resource := Resource.new()
	var declined_key := "ID:" + str(declined_resource.get_instance_id())
	_service.queue_edited_resource_preview(declined_resource, self, &"_receive_cold", null)
	_expect(await _entered(decline.entered), "declining worker did not enter")
	_service.remove_preview_generator(skipped)
	decline.release.post()
	deadline = Time.get_ticks_msec() + 3000
	while not _received.has(declined_key) and Time.get_ticks_msec() < deadline:
		await get_tree().process_frame
	_expect(_received.get(declined_key) == [true, Vector2i.ZERO] and skipped.hits == 0,
		"worker claimed a generator removed after its snapshot")
	_service.remove_preview_generator(decline)
	print("PREVIEW_WORKER_SNAPSHOT removed_candidate_calls=", skipped.hits)

	if _failure:
		get_tree().quit(1)
		return
	var last := WorkerGenerator.new()
	last.entered = Semaphore.new()
	last.release = Semaphore.new()
	var last_resource := Resource.new()
	_service.add_preview_generator(last)
	_service.queue_edited_resource_preview(last_resource, self, &"_receive_cold", null)
	if not await _entered(last.entered):
		last.release.post()
		_expect(false, "shutdown worker did not enter")
		get_tree().quit(1)
		return
	_service.remove_preview_generator(last)
	var shutdown_gate := last.release
	last = null
	_service.connect(&"_preview_worker_probe_abort_removed", shutdown_gate.post, CONNECT_ONE_SHOT)
	_service.call(&"_preview_worker_probe_stop")
	print("PREVIEW_WORKER_RESULT failed=", _failure, " display=", DisplayServer.get_name())
	get_tree().quit(int(_failure))

func _entered(semaphore: Semaphore) -> bool:
	var deadline := Time.get_ticks_msec() + 3000
	while not semaphore.try_wait():
		if Time.get_ticks_msec() >= deadline:
			return false
		await get_tree().process_frame
	return true

func _receive_cold(key: String, texture: Texture2D, _small: Texture2D, _data: Variant) -> void:
	_received[key] = [Thread.is_main_thread(), Vector2i(texture.get_size()) if texture else Vector2i.ZERO]

func _receive_warm(key: String, _texture: Texture2D, _small: Texture2D, _data: Variant) -> void:
	_warm_deliveries += 1
	_warm_on_main = _warm_on_main and Thread.is_main_thread()
	var reentry := Reentry.new()
	reentry.service = _service
	reentry.path = key
	if key.begins_with("ID:"):
		reentry.resource = _hot_resource
	var caller := Thread.new()
	_expect(caller.start(reentry.request) == OK, "hot cache reentry thread failed")
	if not caller.is_started():
		return
	_reentries.append(caller)
	var deadline := Time.get_ticks_msec() + 1000
	while not reentry.called.try_wait():
		if Time.get_ticks_msec() >= deadline:
			_warm_unlocked = false
			print("PREVIEW_WORKER_HOT_BLOCKED key=", key)
			_expect(false, "hot callback held the preview mutex")
			return
		OS.delay_msec(1)
	_expect(reentry.hit and reentry.hit_off_main, "the other thread did not receive a synchronous hot hit")

func _join_reentries() -> void:
	for caller in _reentries:
		caller.wait_to_finish()
	_reentries.clear()

func _expect(ok: bool, message: String) -> void:
	if not ok:
		_failure = true
		print("PREVIEW_WORKER_FAILURE ", message)
