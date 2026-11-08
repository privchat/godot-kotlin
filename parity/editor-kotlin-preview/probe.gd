@tool
extends EditorPlugin

const EXTENSION := "res://addons/godot-kotlin/godot_kotlin.gdextension"
const SCRIPT := "res://scripts/kotlin_preview_generator.kt"
const LIB_DIR := "res://addons/godot-kotlin/bin/debug"
const LIB := "libgodot_kotlin_binding.dylib"
const BEFORE_DISPATCH := &"_preview_worker_probe_before_main_dispatch"

var _service: EditorResourcePreview
var _generator: EditorResourcePreviewGenerator
var _deliveries: Dictionary
var _action: String
var _action_resource: int
var _action_count := 0
var _reload_status := -1
var _failed := false

func _enter_tree() -> void:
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
	var first_texture: Texture2D = first_result[1] if first_result.size() == 2 else null
	var texture_id := first_texture.get_instance_id() if first_texture else 0
	first_texture = null
	first_result.clear()
	_expect(_generator.call("preview_calls") == 1, "Kotlin did not generate the first texture exactly once")
	var cached: Array = await _preview(first)
	_expect(_is_texture(cached) and cached[1].get_instance_id() == texture_id
		and _generator.call("preview_calls") == 1, "the hot cache did not retain the native texture")
	cached.clear()
	print("KOTLIN_PREVIEW_TEXTURE size=8x4 callbacks=1 cached=true main=true")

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
	_expect(_is_empty(await _preview(pending_reload)), "old request crossed the script incarnation")
	_expect(_action_count == 2 and _reload_status == GDExtensionManager.LOAD_STATUS_OK, "real GDExtension reload failed")
	for i in 10:
		await get_tree().process_frame
	if not _expect(_generator.has_method("preview_calls") and _generator.call("preview_calls") == 0,
			"new Kotlin incarnation did not restore or inherited old calls"):
		get_tree().quit(1)
		return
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
	print("KOTLIN_PREVIEW_STOP pending=cancelled")
	print("KOTLIN_PREVIEW_RESULT failed=", _failed, " display=", DisplayServer.get_name())
	get_tree().quit(int(_failed))

func _arm(action: String, resource: Resource) -> void:
	_action = action
	_action_resource = resource.get_instance_id()

func _before_dispatch(target_id: int, resource_id: int) -> void:
	if _action.is_empty() or target_id != _generator.get_instance_id() or resource_id != _action_resource:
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
			if _expect(removed == OK and linked == OK, "could not switch to a fresh dylib path"):
				_reload_status = GDExtensionManager.reload_extension(EXTENSION)
		"stop":
			_service.call(&"_preview_worker_probe_stop")

func _preview(resource: Resource) -> Array:
	var key := "ID:" + str(resource.get_instance_id())
	_service.queue_edited_resource_preview(resource, self, &"_receive", null)
	var deadline := Time.get_ticks_msec() + 5000
	while not _deliveries.has(key) and Time.get_ticks_msec() < deadline:
		await get_tree().process_frame
	if not _expect(_deliveries.has(key), "preview delivery timed out"):
		return []
	var answer: Array = _deliveries[key]
	_deliveries.erase(key)
	return answer

func _receive(key: String, texture: Texture2D, _small: Texture2D, _data: Variant) -> void:
	_deliveries[key] = [Thread.is_main_thread(), texture]

func _is_texture(answer: Array) -> bool:
	return answer.size() == 2 and answer[0] and answer[1] is ImageTexture and answer[1].get_size() == Vector2(8, 4)

func _is_empty(answer: Array) -> bool:
	return answer.size() == 2 and answer[0] and answer[1] == null

func _expect(condition: bool, message: String) -> bool:
	if not condition:
		_failed = true
		print("KOTLIN_PREVIEW_FAILURE ", message)
	return condition
