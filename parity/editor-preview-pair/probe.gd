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
	return await wait_reply("ID:" + str(item.get_instance_id()), tag)

func fetch_path(path: String, tag: String) -> Array:
	service.queue_resource_preview(path, self, &"_receive", tag)
	return await wait_reply(path, tag)

func wait_reply(key: String, tag: String) -> Array:
	var deadline := Time.get_ticks_msec() + 4000
	while not replies.has(tag) and Time.get_ticks_msec() < deadline:
		await get_tree().process_frame
	var result: Array = replies.get(tag, ["", null, null])
	check(result[0] == key, "delivery " + tag)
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
	if pixels != null and not pixels.is_empty() and pixels.get_size() == viewport.size:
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

func verify_gradients() -> void:
	# Unique files force generation even when another renderer has warmed the cache.
	var requests := {}
	for i in 32:
		var path := "res://fixtures/ramp-%s-%s.tres" % [OS.get_process_id(), i]
		var file := FileAccess.open(path, FileAccess.WRITE)
		check(file != null, "gradient fixture")
		if file == null:
			return
		file.store_string('[gd_resource type="Gradient" format=3]\n\n[resource]\n')
		file.close()
		var tag := "ramp-%s" % i
		requests[tag] = path
		service.queue_resource_preview(path, self, &"_receive", tag)
	var delivered := 0
	for tag in requests:
		var row := await wait_reply(requests[tag], tag)
		if not (row[1] is ImageTexture and row[2] is ImageTexture):
			check(false, "gradient delivery " + tag)
			continue
		var ramp: Image = row[1].get_image()
		if ramp == null or ramp.get_height() != 1 or ramp.get_width() < 2:
			check(false, "gradient dimensions")
			continue
		var correct := true
		for x in ramp.get_width():
			var pixel := ramp.get_pixel(x, 0)
			var level := float(x) / (ramp.get_width() - 1)
			if absf(pixel.r - level) > 0.004 or pixel.r != pixel.g or pixel.g != pixel.b or pixel.a != 1.0:
				correct = false
				break
		check(correct, "gradient pixels " + tag)
		if delivered == 0:
			check(ramp.save_png(OS.get_environment("PAIR_LOGS").path_join("gradient.png")) == OK, "gradient capture")
		if correct:
			delivered += 1
	print("PAIR_GRADIENT delivered=", delivered)

func exercise_disk(kotlin: bool) -> void:
	var native := "res://fixtures/gradient.tres"
	var gradient := await fetch_path(native, "gradient")
	check(gradient[1] is ImageTexture and gradient[2] is ImageTexture, "native preview")
	var path := "res://fixtures/saved.tres"
	var other := "res://fixtures/missing.tres"
	var cache := EditorInterface.get_editor_paths().get_cache_dir()
	var digest := ProjectSettings.globalize_path(path).md5_text()
	var index := cache.path_join("resthumb-%s.txt" % digest)
	generator = EditorResourcePreviewGenerator.new()
	generator.set_script(load("res://scripts/kotlin_preview_metadata_generator.kt" if kotlin else SCRIPT))
	var weak: WeakRef = weakref(generator)
	print("PAIR_INDEX prior=", FileAccess.file_exists(index))
	check(register(kotlin), "path registration")
	var original := await fetch_path(path, "saved")
	var hot := await fetch_path(path, "saved-hot")
	var generated: bool = original[1] != null and hot == original and generator.call("preview_calls") == 1
	var lines := FileAccess.get_file_as_string(index).split("\n")
	var metadata: Variant = str_to_var(lines[4]) if lines.size() > 4 else null
	check(metadata == {"kotlin_probe": "path", "caption": "Kotlin ✓ preview"}, "path metadata")
	unregister(kotlin)
	var removed := await fetch_path(path, "path-removed")
	var blank := await fetch_path(other, "path-miss")
	var cleared: bool = removed[1] == null and removed[2] == null and blank[1] == null
	check(register(kotlin), "path registration restored")
	var restored := await fetch_path(path, "path-restored")
	var added := await fetch_path(other, "path-added")
	var repeat := await fetch_path(path, "path-repeat")
	var fresh: bool = restored[1] != null and restored[1] != original[1] and restored == repeat \
			and added[1] != null and generator.call("preview_calls") == 3
	var unchanged := await fetch_path(native, "gradient-hot")
	check(gradient == unchanged, "native cache evicted")
	print("PAIR_DISK generated=", generated, " cleared=", cleared, " fresh=", fresh, " calls=", generator.call("preview_calls"))
	check(generated and cleared and fresh, "path registry cache")
	if restored[1] and added[1]:
		await draw_texture(restored[1], "path-restored", false)
		await draw_texture(added[1], "path-added", false)
	unregister(kotlin)
	if not kotlin:
		generator.call("release_reference")
	generator = null
	await get_tree().process_frame
	check(weak.get_ref() == null, "path generator retained")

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
		await exercise_disk(kotlin)
		await verify_gradients()
	for frame in 60:
		await get_tree().process_frame
	check(weak.get_ref() == null, "retained generator")
	print("PAIR_RESULT passed=", not failed, " registered=", registered, " deliveries=", replies.size(), " released=", weak.get_ref() == null)
	get_tree().quit(int(failed))
