@tool
extends EditorPlugin

const SCRIPT := "res://scripts/kotlin_preview_generator.kt"
const COUNTS := {"direct": [1, 0, 2], "automatic": [1, 1, 1], "refused": [1, 1, 2], "fallback": [1, 1, 2]}
var generator: EditorResourcePreviewGenerator
var service: EditorResourcePreview
var replies := {}
var failed := false

func _enter_tree() -> void:
	if OS.has_environment("PAIR_LOGS"):
		_run.call_deferred()

func check(ok: bool, what: String) -> void:
	if not ok:
		failed = true
		push_error("PAIR_FAILURE " + what)

func _receive(key: String, texture: Texture2D, small: Texture2D, tag: String) -> void:
	check(Thread.is_main_thread() and not replies.has(tag), "duplicate or off-thread " + tag)
	replies[tag] = [key, texture, small]

func fetch(item: Resource, tag: String) -> Array:
	service.queue_edited_resource_preview(item, self, &"_receive", tag)
	var deadline := Time.get_ticks_msec() + 4000
	while not replies.has(tag) and Time.get_ticks_msec() < deadline:
		await get_tree().process_frame
	var result: Array = replies.get(tag, ["", null, null])
	check(result[0] == "ID:" + str(item.get_instance_id()), "delivery " + tag)
	return result

func draw_texture(texture: Texture2D, name_tag: String, padded: bool) -> void:
	var viewport := SubViewport.new()
	viewport.size = Vector2i(texture.get_size())
	viewport.transparent_bg = true
	viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	var view := TextureRect.new()
	view.texture = texture
	view.size = Vector2(viewport.size)
	viewport.add_child(view)
	add_child(viewport)
	await get_tree().process_frame
	RenderingServer.force_draw(false)
	var pixels := viewport.get_texture().get_image()
	check(pixels != null and pixels.get_size() == viewport.size, name_tag)
	if pixels != null:
		var color := pixels.get_pixelv(viewport.size / 2)
		check(absf(color.r - 0.2) < 0.02 and absf(color.g - 0.5) < 0.02 and absf(color.b - 0.8) < 0.02 and color.a > 0.99, "center " + name_tag)
		check((pixels.get_pixel(0, 0).a < 0.01) == padded, "padding " + name_tag)
		check(pixels.save_png(OS.get_environment("PAIR_LOGS").path_join(name_tag + ".png")) == OK, "save")
	viewport.free()

func exercise(mode: String) -> void:
	generator.call("configure_small_preview", mode)
	var item := Resource.new()
	var row := await fetch(item, mode)
	check(row[1] is ImageTexture and row[1].get_size() == Vector2(8, 4), "primary " + mode)
	if row[1]:
		await draw_texture(row[1], mode, false)
	var small: Texture2D = row[2]
	check((small == null) == (mode == "refused"), "small " + mode)
	if small:
		var size := small.get_size()
		check(small != row[1] and (size == Vector2(3, 2) if mode == "direct" else size.x == size.y and size.x > 0), "size")
		await draw_texture(small, mode + "-small", mode != "direct")
	var hot := await fetch(item, mode + "-hot")
	check(row == hot and Array(generator.call("small_preview_counts")) == COUNTS[mode], "cache " + mode)
	print("PAIR_MODE ", mode, " counts=", Array(generator.call("small_preview_counts")), " cached=", row == hot)

func register(kotlin: bool) -> bool:
	if kotlin:
		return generator.call("register_preview")
	service.add_preview_generator(generator)
	return true

func unregister(kotlin: bool) -> void:
	if kotlin:
		check(generator.call("unregister_preview"), "unregister")
	else:
		service.remove_preview_generator(generator)

func edit_resource() -> void:
	var item := Resource.new()
	var history := UndoRedo.new()
	history.create_action("Rename")
	history.add_do_property(item, &"resource_name", "new")
	history.add_undo_property(item, &"resource_name", "")
	generator.call("configure_small_preview", "direct")
	var original := await fetch(item, "original")
	history.commit_action()
	check(item.resource_name == "new", "rename")
	generator.call("configure_small_preview", "refused")
	var edited := await fetch(item, "edited")
	check(edited[1] != null and edited[1] != original[1] and edited[2] == null, "stale after edit")
	check(history.undo() and item.resource_name.is_empty(), "undo")
	history.free()
	generator.call("configure_small_preview", "direct")
	var restored := await fetch(item, "undo")
	var hot := await fetch(item, "undo-hot")
	check(restored[1] != null and restored[1] != edited[1] and restored[2] != null, "stale after undo")
	check(restored == hot and Array(generator.call("small_preview_counts")) == COUNTS["direct"], "undo cache")
	if restored[2]:
		await draw_texture(restored[2], "undo-small", false)

func replace_generator(kotlin: bool) -> void:
	# Keep the same resource alive across a plugin disable/enable cycle.
	var item := Resource.new()
	generator.call("configure_small_preview", "direct")
	var old := await fetch(item, "old")
	check(old[1] != null and old[2] != null, "pre-disable preview")
	unregister(kotlin)
	var removed := await fetch(item, "disabled")
	var negative := Resource.new()
	var miss := await fetch(negative, "negative")
	check(miss[1] == null and miss[2] == null, "negative control")
	check(register(kotlin), "re-enable")
	for target in [item, negative]:
		var tag := "replaced" if target == item else "added"
		generator.call("configure_small_preview", "refused")
		var row := await fetch(target, tag)
		var hot := await fetch(target, tag + "-hot")
		var fresh: bool = row[1] != null and row[1] != old[1] and row[2] == null
		var cached := hot == row and Array(generator.call("small_preview_counts")) == COUNTS["refused"]
		print("PAIR_CYCLE ", tag, " cleared=", removed[1] == null and removed[2] == null, " fresh=", fresh, " cached=", cached)
		check(removed[1] == null and removed[2] == null and fresh and cached, tag)
		if fresh:
			await draw_texture(row[1], tag, false)

func _run() -> void:
	for frame in 15:
		await get_tree().process_frame
	while EditorInterface.get_resource_filesystem().is_scanning():
		await get_tree().process_frame
	service = EditorInterface.get_resource_previewer()
	generator = EditorResourcePreviewGenerator.new()
	generator.set_script(load(SCRIPT))
	var weak: WeakRef = weakref(generator)
	var kotlin := SCRIPT.ends_with(".kt")
	var official := DisplayServer.get_name() == "headless"
	var registered := register(kotlin)
	check(registered == (not official or not kotlin), "registration")
	if official and registered:
		var item := Resource.new()
		service.queue_edited_resource_preview(item, self, &"_receive", "control")
		await get_tree().create_timer(0.6).timeout
		check(replies.is_empty(), "headless delivery")
	elif not official and registered:
		check(RenderingServer.get_rendering_device() != null, "device")
		for mode in COUNTS:
			await exercise(mode)
		await edit_resource()
		await replace_generator(kotlin)
	if registered:
		unregister(kotlin)
		if not kotlin:
			generator.call("release_reference")
	generator = null
	if not official:
		var missing := await fetch(Resource.new(), "removed")
		check(missing[1] == null and missing[2] == null, "generated after removal")
	for frame in 60:
		await get_tree().process_frame
	check(weak.get_ref() == null, "retained generator")
	print("PAIR_RESULT passed=", not failed, " registered=", registered, " deliveries=", replies.size(), " released=", weak.get_ref() == null)
	get_tree().quit(int(failed))
