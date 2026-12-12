@tool
extends EditorPlugin

const SAMPLE := "res://probe-font.woff2"
const PROVIDER := "res://scripts/kotlin_font_validation.kt"

func _enter_tree() -> void:
	_run.call_deferred()

func _run() -> void:
	var fs := EditorInterface.get_resource_filesystem()
	for frame in 1200:
		if not fs.is_scanning() and not fs.get_file_type(SAMPLE).is_empty():
			break
		await get_tree().process_frame
	var script := load(PROVIDER) as Script
	var stock := TextServerManager.get_primary_interface()
	if fs.is_scanning() or fs.get_file_type(SAMPLE).is_empty() or script == null or not script.can_instantiate() or stock == null:
		print("FONT_VALIDATION_RESULT failures=1 setup=false")
		get_tree().quit(1)
		return
	var proxy := TextServerExtension.new()
	proxy.set_script(script)
	var source := FileAccess.get_file_as_bytes(SAMPLE)
	var failures := 0
	var previous_output := ""
	var previous_digest := ""
	for step in ["accept", "reject", "recover"]:
		var accept: bool = step != "reject"
		var rid := stock.create_font()
		stock.font_set_data(rid, source)
		if not rid.is_valid() or not stock.font_has_char(rid, 65) or not proxy.has_method("configure_font_validation"):
			if stock.has(rid):
				stock.free_rid(rid)
			failures += 1
			break
		proxy.call("configure_font_validation", stock, rid, accept)

		# Install after the editor's pre-import progress update. The virtual
		# restores the primary before the importer serializes or destroys the FontFile.
		var install := func(_paths): TextServerManager.set_primary_interface(proxy)
		fs.resources_reimporting.connect(install, CONNECT_ONE_SHOT)
		fs.reimport_files(PackedStringArray([SAMPLE]))
		if fs.resources_reimporting.is_connected(install):
			fs.resources_reimporting.disconnect(install)
		var restored := TextServerManager.get_primary_interface() == stock
		if not restored:
			TextServerManager.set_primary_interface(stock)
		var freed := not stock.has(rid)
		if not freed:
			stock.free_rid(rid)

		var sidecar := ConfigFile.new()
		var read := sidecar.load(SAMPLE + ".import") == OK
		var valid: bool = read and sidecar.get_value("remap", "valid", true) == true
		var output: String = sidecar.get_value("remap", "path", "")
		var payload := false
		if accept and valid and not output.is_empty() and FileAccess.file_exists(output):
			var loaded := ResourceLoader.load(output, "FontFile", ResourceLoader.CACHE_MODE_IGNORE) as FontFile
			payload = loaded != null and loaded.data == source and loaded.has_char(65)
			previous_output = output
			previous_digest = FileAccess.get_sha256(output)
		elif not accept and not valid:
			payload = (not previous_digest.is_empty() and FileAccess.file_exists(previous_output)
				and FileAccess.get_sha256(previous_output) == previous_digest)
		var verified: bool = proxy.call("font_validation_calls") == 1 and proxy.call("font_validation_verified")
		var okay: bool = read and valid == accept and payload and verified and restored and freed
		failures += int(not okay)
		print("FONT_VALIDATION_CASE step=", step, " valid=", valid, " payload=", payload,
			" callback=", verified, " primary_restored=", restored, " rid_released=", freed)
	proxy = null
	if "--require-rendering-device" in OS.get_cmdline_user_args():
		failures += int(not await _render_font(previous_output))
	await get_tree().process_frame
	print("FONT_VALIDATION_RESULT failures=", failures)
	get_tree().quit(int(failures > 0))

func _render_font(path: String) -> bool:
	if RenderingServer.get_rendering_device() == null or path.is_empty():
		return false
	var font := ResourceLoader.load(path, "FontFile", ResourceLoader.CACHE_MODE_IGNORE) as FontFile
	if font == null:
		return false
	var viewport := SubViewport.new()
	viewport.size = Vector2i(128, 56)
	viewport.transparent_bg = true
	viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	var label := Label.new()
	label.text = "Aa"
	label.add_theme_font_override("font", font)
	label.add_theme_font_size_override("font_size", 32)
	viewport.add_child(label)
	add_child(viewport)
	await get_tree().process_frame
	RenderingServer.force_draw(false)
	var pixels := viewport.get_texture().get_image()
	var bounds := pixels.get_used_rect() if pixels != null else Rect2i()
	var visible := bounds.size.x > 10 and bounds.size.y > 10 and bounds.size != viewport.size
	if visible:
		var hashing := HashingContext.new()
		hashing.start(HashingContext.HASH_SHA256)
		hashing.update(pixels.get_data())
		print("FONT_VALIDATION_METAL size=", pixels.get_size(), " sha256=", hashing.finish().hex_encode())
	viewport.free()
	return visible
