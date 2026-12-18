@tool
extends EditorPlugin

const EXTENSION := "res://addons/godot-kotlin/godot_kotlin.gdextension"
const SCRIPT := "res://scripts/kotlin_preview_generator.kt"
const METADATA_SCRIPT := "res://scripts/kotlin_preview_metadata_generator.kt"
const METADATA_RESOURCE := "res://kotlin-preview-metadata.tres"
const METADATA_METHOD := &"_preview_worker_probe_metadata"
const METADATA_CAPTION := "Kotlin ✓ preview"
const LIB_DIR := "res://addons/godot-kotlin/bin/debug"
const LIB := "libgodot_kotlin_binding.dylib"
const BEFORE_DISPATCH := &"_preview_worker_probe_before_main_dispatch"
const RELOAD_STATE := &"kotlin_preview_reload_state"

var _service: EditorResourcePreview
var _generator: EditorResourcePreviewGenerator
var _deliveries: Dictionary
var _action: String
var _action_resource: int
var _action_count := 0
var _worker_dispatches := 0
var _failed := false

func _enter_tree() -> void:
	if OS.get_environment("GODOT_KOTLIN_PREVIEW_PROBE") == "1":
		_run.call_deferred()

func _run() -> void:
	_service = get_editor_interface().get_resource_previewer()
	_generator = EditorResourcePreviewGenerator.new()
	_generator.set_script(load(SCRIPT))
	if not _expect(_generator.has_method("register_preview"), "could not mount Kotlin generator"):
		get_tree().quit(1)
		return
	var registered: bool = _generator.call("register_preview")
	if OS.get_environment("GODOT_KOTLIN_PREVIEW_OFFICIAL") == "1":
		_expect(not registered, "official engine unexpectedly registered an adapter")
		_generator = null
		print("KOTLIN_PREVIEW_OFFICIAL registered=", registered, " display=", DisplayServer.get_name())
		get_tree().quit(int(_failed))
		return
	if not _expect(registered and _service.has_signal(BEFORE_DISPATCH), "missing worker adapter or probe hook"):
		get_tree().quit(1)
		return

	_expect(not _generator.call("register_preview"), "duplicate registration was accepted")
	_service.connect(BEFORE_DISPATCH, _before_dispatch)
	var first := Resource.new()
	var first_result: Array = await _preview(first)
	_expect(_is_texture(first_result), "the first native texture did not reach the main-thread receiver")
	var first_texture: Texture2D = first_result[1] if first_result.size() == 3 else null
	var texture_id := first_texture.get_instance_id() if first_texture else 0
	first_texture = null
	first_result.clear()
	_expect(_generator.call("preview_calls") == 1, "Kotlin did not generate the first texture exactly once")
	var cached: Array = await _preview(first)
	_expect(_is_texture(cached) and cached[1].get_instance_id() == texture_id
		and _generator.call("preview_calls") == 1, "the hot cache did not retain the native texture")
	if OS.get_environment("GODOT_KOTLIN_PREVIEW_METAL") == "1" and _is_texture(cached):
		var pixels_match := await _check_rendered_texture(cached[1])
		_expect(pixels_match, "Metal did not render the cached Kotlin preview texture")
		print("KOTLIN_PREVIEW_METAL pixels_match=", pixels_match)
	var default_small: bool = _is_texture(cached) and cached[2] == null and _has_small_counts([1, 1, 0])
	cached.clear()
	print("KOTLIN_PREVIEW_TEXTURE size=8x4 callbacks=1 cached=true main=true")

	var idle := OS.get_environment("GODOT_PREVIEW_WORKER_PROBE") == "2"
	if not idle:
		_expect(_worker_dispatches == 1, "the worker did not hand the first Kotlin callback to main")
	await _verify_small_previews(default_small)
	await _verify_metadata_previews()
	if idle:
		await _idle_finish()
		return

	var pending_remove := Resource.new()
	_arm("remove", pending_remove)
	_expect(_is_empty(await _preview(pending_remove)), "removed pending callback returned a texture")
	_expect(_action_count == 1 and _generator.call("preview_calls") == 1, "unregister did not cancel before Kotlin")
	var unregistered := Resource.new()
	_expect(_is_empty(await _preview(unregistered)) and _generator.call("preview_calls") == 1, "unregistered callback ran")
	print("KOTLIN_PREVIEW_UNREGISTER pending=cancelled later=none")

	_expect(_generator.call("register_preview"), "could not re-register before reload")
	var pending_reload := Resource.new()
	_arm("reload", pending_reload)
	# The editor reloads every script, canceling suspended GDScript functions. Carry
	# the resource, generator and receiver state across it outside this script.
	Engine.set_meta(RELOAD_STATE, {
		"generator": _generator,
		"resource": pending_reload,
		"deliveries": _deliveries,
		"failure": _failed,
		"actions": _action_count,
		"deadline": Time.get_ticks_msec() + 8000,
	})
	_service.queue_edited_resource_preview(pending_reload, self, &"_receive", null)

func _check_rendered_texture(texture: Texture2D) -> bool:
	if RenderingServer.get_rendering_device() == null:
		return false
	var viewport := SubViewport.new()
	viewport.size = Vector2i(texture.get_size())
	viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	var view := TextureRect.new()
	view.texture = texture
	view.size = Vector2(viewport.size)
	viewport.add_child(view)
	add_child(viewport)
	await get_tree().process_frame
	RenderingServer.force_draw(false)
	var pixels := viewport.get_texture().get_image()
	var matches := pixels != null and pixels.get_size() == viewport.size and pixels.get_width() > 6 and pixels.get_height() > 2
	if matches:
		for position in [Vector2i(1, 1), Vector2i(6, 2)]:
			var pixel := pixels.get_pixelv(position)
			matches = (matches and absf(pixel.r - 0.2) < 0.02 and absf(pixel.g - 0.5) < 0.02
				and absf(pixel.b - 0.8) < 0.02 and pixel.a > 0.99)
	viewport.free()
	return matches

func _verify_small_previews(default_small: bool) -> void:
	var direct := await _check_small_preview("direct", [1, 0, 2], Vector2(3, 2))
	var automatic := await _check_small_preview("automatic", [1, 1, 1], Vector2(-1, -1))
	var refused := await _check_small_preview("refused", [1, 1, 2], Vector2.ZERO)
	var fallback := await _check_small_preview("fallback", [1, 1, 2], Vector2(-1, -1))
	var unavailable_image := await _check_unavailable_small_image()
	var recovery := await _check_small_preview("automatic", [1, 1, 1], Vector2(-1, -1))
	_generator.call("configure_small_preview", "")
	_expect(default_small and direct and automatic and refused and fallback and unavailable_image and recovery,
		"secondary preview dispatch or delivery differed")
	print("KOTLIN_PREVIEW_SMALL default=", default_small, " direct=", direct, " automatic=", automatic,
		" refused=", refused, " fallback=", fallback, " unavailable_image=", unavailable_image, " recovery=", recovery)

func _check_small_preview(mode: String, counts: Array, size: Vector2) -> bool:
	_generator.call("configure_small_preview", mode)
	var resource := Resource.new()
	var result: Array = await _preview(resource)
	if not _is_texture(result) or not _has_small_counts(counts):
		return false
	var small: Texture2D = result[2]
	if size == Vector2.ZERO:
		return small == null
	if not small is ImageTexture or small == result[1]:
		return false
	var observed := small.get_size()
	return observed == size if size.x > 0 else observed.x > 0 and observed.x == observed.y

func _check_unavailable_small_image() -> bool:
	_generator.call("configure_small_preview", "unavailable_image")
	var resource := Resource.new()
	var result: Array = await _preview(resource)
	return result.size() == 3 and result[0] and result[1] is ImageTexture and result[1].get_size() == Vector2.ZERO \
		and result[2] == null and _has_small_counts([1, 1, 1])

func _has_small_counts(expected: Array) -> bool:
	return _generator.call("small_preview_counts") == expected

func _verify_metadata_previews() -> void:
	if not _expect(_generator.call("unregister_preview") and _service.has_method(METADATA_METHOD),
			"metadata probe could not isolate its registration"):
		return
	var generator := EditorResourcePreviewGenerator.new()
	generator.set_script(load(METADATA_SCRIPT))
	if not _expect(generator.has_method("register_preview") and generator.call("register_preview"),
			"metadata generator could not register"):
		_generator.call("register_preview")
		return

	var resource := Resource.new()
	var key := "ID:" + str(resource.get_instance_id())
	var delivered: Array = await _preview(resource)
	var expected := {"kotlin_probe": "resource", "caption": METADATA_CAPTION}
	var resource_ok: bool = _is_texture(delivered) and _preview_metadata(key) == expected
	var changed_copy := _preview_metadata(key)
	changed_copy["caption"] = "producer-owned cache must retain its value"
	var cached_ok: bool = _is_texture(await _preview(resource)) and _preview_metadata(key) == expected \
		and generator.call("preview_calls") == 1 and generator.call("late_metadata_write_refused")

	# Publish after registration to avoid the editor pre-caching a missing preview.
	var file := FileAccess.open(METADATA_RESOURCE, FileAccess.WRITE)
	var path_ok := false
	if _expect(file != null, "metadata fixture could not create its path resource"):
		file.store_string('[gd_resource type="Resource" format=3]\n\n[resource]\n')
		file.close()
		_service.queue_resource_preview(METADATA_RESOURCE, self, &"_receive", null)
		var path_delivery: Array = await _wait_for_key(METADATA_RESOURCE)
		var path_expected := {"kotlin_probe": "path", "caption": METADATA_CAPTION}
		path_ok = _is_texture(path_delivery) and _preview_metadata(METADATA_RESOURCE) == path_expected \
			and _preview_disk_metadata(METADATA_RESOURCE) == path_expected \
			and generator.call("preview_calls") == 2 and generator.call("late_metadata_write_refused")

	var invalid := await _metadata_refusal(generator, "invalid", true)
	var declined := await _metadata_refusal(generator, "decline", false)
	var wrong_texture := await _metadata_refusal(generator, "wrong_texture", false)
	var restored: bool = generator.call("unregister_preview") and _generator.call("register_preview")
	_expect(resource_ok and cached_ok and path_ok and invalid and declined and wrong_texture and restored,
		"metadata did not reach the cache or escaped an invalid transaction")
	print("KOTLIN_PREVIEW_METADATA resource=", resource_ok, " path=", path_ok, " cached=", cached_ok,
		" invalid_refused=", invalid, " declined=", declined, " wrong_texture=", wrong_texture)

func _metadata_refusal(generator: EditorResourcePreviewGenerator, mode: String, has_image: bool) -> bool:
	generator.call("configure_metadata_probe", mode)
	var resource := Resource.new()
	var delivery: Array = await _preview(resource)
	return (_is_texture(delivery) if has_image else _is_empty(delivery)) \
		and _preview_metadata("ID:" + str(resource.get_instance_id())).is_empty() \
		and generator.call("late_metadata_write_refused")

func _preview_metadata(key: String) -> Dictionary:
	return _service.call(METADATA_METHOD, key)

func _preview_disk_metadata(path: String) -> Variant:
	var cache := EditorInterface.get_editor_paths().get_cache_dir()
	var digest := ProjectSettings.globalize_path(path).md5_text()
	var text := FileAccess.get_file_as_string(cache.path_join("resthumb-%s.txt" % digest))
	var lines := text.split("\n")
	return str_to_var(lines[4]) if lines.size() > 4 else null

func _idle_finish() -> void:
	var pending := Resource.new()
	_service.queue_edited_resource_preview(pending, self, &"_receive", null)
	_expect(_generator.call("unregister_preview"), "could not remove the idle registration")
	_expect(_is_empty(await _wait_for_preview(pending)), "removed idle generator ran on queued work")
	_expect(_is_empty(await _preview(Resource.new())), "unregistered idle generator ran on later work")
	_expect(_generator.call("preview_calls") == 1 and _worker_dispatches == 0,
		"idle scheduling called Kotlin again or entered the worker dispatch")
	_service.disconnect(BEFORE_DISPATCH, _before_dispatch)
	_generator = null
	print("KOTLIN_PREVIEW_IDLE worker_dispatches=", _worker_dispatches, " queued_after_unregister=none")
	print("KOTLIN_PREVIEW_RESULT failed=", _failed, " display=", DisplayServer.get_name())
	get_tree().quit(int(_failed))

func _process(_delta: float) -> void:
	if not Engine.has_meta(RELOAD_STATE):
		return
	var state: Dictionary = Engine.get_meta(RELOAD_STATE)
	var generator: EditorResourcePreviewGenerator = state.generator
	var resource: Resource = state.resource
	var key := "ID:" + str(resource.get_instance_id())
	var deliveries: Dictionary = state.deliveries
	var restored: bool = generator.has_method("preview_calls") and generator.call("preview_calls") == 0
	if state.actions == 2 and restored and deliveries.has(key):
		_generator = generator
		_service = get_editor_interface().get_resource_previewer()
		_deliveries = deliveries
		_action_count = state.actions
		_failed = state.failure
		Engine.remove_meta(RELOAD_STATE)
		var delivery: Array = deliveries[key]
		deliveries.erase(key)
		_after_reload.call_deferred(delivery)
	elif Time.get_ticks_msec() >= state.deadline:
		Engine.remove_meta(RELOAD_STATE)
		_expect(false, "the old request did not cancel or the new Kotlin incarnation did not restore")
		get_tree().quit(1)

func _after_reload(delivery: Array) -> void:
	_expect(_is_empty(delivery), "old request crossed the script incarnation")
	if not _service.is_connected(BEFORE_DISPATCH, _before_dispatch):
		_service.connect(BEFORE_DISPATCH, _before_dispatch)
	var detached := Resource.new()
	_expect(_is_empty(await _preview(detached)), "reload retained the old registration")
	_expect(_generator.call("register_preview"), "new Kotlin incarnation could not register")
	var remounted := Resource.new()
	_expect(_is_texture(await _preview(remounted)) and _generator.call("preview_calls") == 1,
		"new Kotlin incarnation could not generate")
	print("KOTLIN_PREVIEW_RELOAD pending=cancelled re_registered=true new_calls=1")

	var pending_stop := Resource.new()
	_arm("stop", pending_stop)
	_expect(_is_empty(await _preview(pending_stop)), "shutdown pending callback returned a texture")
	_expect(_action_count == 3 and _generator.call("preview_calls") == 1, "shutdown did not cancel before Kotlin")
	_service.disconnect(BEFORE_DISPATCH, _before_dispatch)
	_generator = null
	# Let the normal editor message queue finish its reload notifications.
	for i in 5:
		await get_tree().process_frame
	print("KOTLIN_PREVIEW_STOP pending=cancelled")
	print("KOTLIN_PREVIEW_RESULT failed=", _failed, " display=", DisplayServer.get_name())
	get_tree().quit(int(_failed))

func _arm(action: String, resource: Resource) -> void:
	_action = action
	_action_resource = resource.get_instance_id()

func _before_dispatch(target_id: int, resource_id: int) -> void:
	if _generator == null or target_id != _generator.get_instance_id():
		return
	_worker_dispatches += 1
	if _action.is_empty() or resource_id != _action_resource:
		return
	_action_count += 1
	var action := _action
	_action = ""
	match action:
		"remove":
			_expect(_generator.call("unregister_preview"), "could not remove pending registration")
		"reload":
			var library_dir := DirAccess.open(LIB_DIR)
			var removed := library_dir.remove(LIB)
			var linked := library_dir.create_link(ProjectSettings.globalize_path(LIB_DIR.path_join("version-b.dylib")),
				ProjectSettings.globalize_path(LIB_DIR.path_join(LIB)))
			var state: Dictionary = Engine.get_meta(RELOAD_STATE)
			state.actions = _action_count
			if _expect(removed == OK and linked == OK and GDExtensionManager.is_extension_loaded(EXTENSION),
					"could not switch to a fresh dylib path"):
				# Enter the normal reload-all path before this pending callback can dispatch.
				ClassDB.class_call_static(&"EditorResourcePreview", &"_preview_worker_probe_reload_extensions")
			else:
				state.failure = true
		"stop":
			_service.call(&"_preview_worker_probe_stop")

func _preview(resource: Resource) -> Array:
	_service.queue_edited_resource_preview(resource, self, &"_receive", null)
	return await _wait_for_preview(resource)

func _wait_for_preview(resource: Resource) -> Array:
	return await _wait_for_key("ID:" + str(resource.get_instance_id()))

func _wait_for_key(key: String) -> Array:
	var deadline := Time.get_ticks_msec() + 5000
	while not _deliveries.has(key) and Time.get_ticks_msec() < deadline:
		await get_tree().process_frame
	if not _expect(_deliveries.has(key), "preview delivery timed out"):
		return []
	var answer: Array = _deliveries[key]
	_deliveries.erase(key)
	return answer

func _receive(key: String, texture: Texture2D, small: Texture2D, _data: Variant) -> void:
	var deliveries: Dictionary = _deliveries
	if Engine.has_meta(RELOAD_STATE):
		deliveries = Engine.get_meta(RELOAD_STATE).deliveries
	deliveries[key] = [Thread.is_main_thread(), texture, small]

func _is_texture(answer: Array) -> bool:
	return answer.size() == 3 and answer[0] and answer[1] is ImageTexture and answer[1].get_size() == Vector2(8, 4)

func _is_empty(answer: Array) -> bool:
	return answer.size() == 3 and answer[0] and answer[1] == null and answer[2] == null

func _expect(condition: bool, message: String) -> bool:
	if not condition:
		_failed = true
		print("KOTLIN_PREVIEW_FAILURE ", message)
	return condition
