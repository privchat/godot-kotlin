extends SceneTree

func _initialize() -> void:
	_run.call_deferred()

func _published(material: Material, name: String) -> bool:
	for property in material.get_property_list():
		if str(property.name) == name:
			return (int(property.usage) & (PROPERTY_USAGE_EDITOR | PROPERTY_USAGE_STORAGE)) == (
				PROPERTY_USAGE_EDITOR | PROPERTY_USAGE_STORAGE)
	return false

func _shader_queries(material: Material) -> bool:
	var drawable := DrawableTexture2D.new()
	drawable.setup(1, 1, DrawableTexture2D.DRAWABLE_FORMAT_RGBA8)
	var source := ImageTexture.create_from_image(Image.create_empty(1, 1, false, Image.FORMAT_RGBA8))
	var region := Rect2i(0, 0, 1, 1)
	var sources: Array[Texture2D] = [source]
	var before: Variant = material.call("kotlin_shader_queries")
	drawable.blit_rect(region, source)
	var no_material: bool = material.call("kotlin_shader_queries") == before
	drawable.blit_rect(region, source, Color.WHITE, 0, material)
	var single: bool = material.call("kotlin_shader_queries") == "1:0"
	drawable.blit_rect_multi(region, sources, [], Color.WHITE, 0, material)
	var multiple: bool = material.call("kotlin_shader_queries") == "2:0"
	material.call("kotlin_shader_mode", false)
	# Only this call should report a mode mismatch. The renderer is a no-op in headless mode.
	drawable.blit_rect(region, source, Color.WHITE, 0, material)
	var changed: bool = material.call("kotlin_shader_queries") == "3:0"
	material.inspect_native_shader_code()
	var shader: bool = material.call("kotlin_shader_queries") == "3:1"
	print("MATERIAL_SHADER_QUERY no_material=", no_material, " single=", single, " multiple=", multiple,
		" changed=", changed, " shader=", shader)
	return no_material and single and multiple and changed and shader

func _run() -> void:
	var material := load("res://scripts/kotlin_material_properties_probe.kt").new() as Material
	if material == null:
		print("MATERIAL_PROPERTIES failure=instantiate")
		quit(1)
		return
	var shader_queries := _shader_queries(material)
	var hidden := not _published(material, "next_pass") and not _published(material, "render_priority")
	material.call("kotlin_material_options", true, false)
	var pass_only := _published(material, "next_pass") and not _published(material, "render_priority")
	material.next_pass = StandardMaterial3D.new()
	material.call("kotlin_material_options", false, true)
	var priority_only := not _published(material, "next_pass") and _published(material, "render_priority")
	material.render_priority = 8
	var path := "user://material-property-witness-%d.tres" % OS.get_process_id()
	var priority_saved := ResourceSaver.save(material, path) == OK
	var priority_text := FileAccess.get_file_as_string(path)
	var serialized_priority := priority_saved and "render_priority = 8" in priority_text and not "next_pass =" in priority_text
	material.call("kotlin_material_options", true, false)
	var pass_saved := ResourceSaver.save(material, path) == OK
	var pass_text := FileAccess.get_file_as_string(path)
	var serialized_pass := pass_saved and "next_pass = SubResource(" in pass_text and not "render_priority =" in pass_text
	var cleared := DirAccess.remove_absolute(path) == OK
	material.next_pass = null
	var reference: WeakRef = weakref(material)
	material = null
	if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
		var lifetime := Node.new()
		lifetime.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _i in range(3):
			lifetime.call("CollectWrappers")
			await process_frame
		lifetime.free()
	await process_frame
	var released := reference.get_ref() == null
	print("MATERIAL_PROPERTIES hidden=", hidden, " pass_only=", pass_only, " priority_only=", priority_only,
		" saved_pass=", serialized_pass, " saved_priority=", serialized_priority, " cleared=", cleared, " released=", released)
	quit(0 if shader_queries and hidden and pass_only and priority_only and serialized_pass and serialized_priority and cleared and released else 1)
