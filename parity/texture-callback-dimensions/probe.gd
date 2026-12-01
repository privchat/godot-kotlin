extends SceneTree


func _initialize() -> void:
	_probe.call_deferred()


func _read(texture: Resource, third_getter: StringName) -> Array:
	return [texture.get_width(), texture.get_height(), texture.call(third_getter)]


func _probe() -> void:
	var stock := OS.get_cmdline_user_args().has("--stock")
	var csharp := OS.get_cmdline_user_args().has("--csharp")
	var scripts := ["kotlin_texture.kt", "kotlin_texture_layered_probe.kt", "kotlin_texture_volume_probe.kt"]
	if csharp:
		scripts = ["KotlinTexture.cs", "TextureLayersReference.cs", "TextureVolumeReference.cs"]
	elif stock:
		scripts = ["stock_texture.gd", "stock_layers.gd", "stock_volume.gd"]
	var getters: Array[StringName] = [&"get_mipmap_count", &"get_layers", &"get_depth"]
	var labels := ["2d", "layered", "3d"]
	var failures := 0
	var ids: Array[int] = []
	for index in scripts.size():
		var script := load("res://scripts/" + scripts[index]) as Script
		if script == null or not script.can_instantiate():
			print("TEXTURE_DIMENSION_FIXTURE_UNAVAILABLE ", scripts[index])
			quit(1)
			return
		var texture := script.new() as Resource
		if texture == null:
			quit(1)
			return
		ids.append(texture.get_instance_id())
		texture.call("kotlin_set_fixture_dimensions", 24, -2147483648, 2147483647)
		var normal := _read(texture, getters[index])
		texture.call("kotlin_set_fixture_dimensions", 2147483647, 9, -2147483648)
		var endpoint := _read(texture, getters[index])
		var wide: Array = []
		if not csharp:
			texture.call("kotlin_set_fixture_dimensions", 4294967325, -4294967266, 17)
			wide.append(_read(texture, getters[index]))
			texture.call("kotlin_set_fixture_dimensions", 31, 19, 4294967319)
			wide.append(_read(texture, getters[index]))
		var ok := normal == [24, -2147483648, 2147483647] and endpoint == [2147483647, 9, -2147483648]
		if not csharp:
			ok = ok and wide == ([[29, 30, 17], [31, 19, 23]] if stock else [[0, 0, 17], [31, 19, 0]])
		failures += 0 if ok else 1
		print("TEXTURE_DIMENSION ", labels[index], " normal=", normal, " endpoint=", endpoint, " wide=", wide)
		texture = null
	if csharp:
		var lifetime := Node.new()
		lifetime.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _index in range(3):
			lifetime.call("CollectWrappers")
			await process_frame
		lifetime.free()
	var released := ids.all(func(id: int) -> bool: return not is_instance_id_valid(id))
	failures += 0 if released else 1
	print("TEXTURE_DIMENSION_RESULT released=", released, " failures=", failures)
	quit(failures)
