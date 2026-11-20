extends SceneTree

func _initialize() -> void:
	_run.call_deferred()

func _published(material: Material, name: String) -> bool:
	for property in material.get_property_list():
		if str(property.name) == name:
			return (int(property.usage) & (PROPERTY_USAGE_EDITOR | PROPERTY_USAGE_STORAGE)) == (
				PROPERTY_USAGE_EDITOR | PROPERTY_USAGE_STORAGE)
	return false

func _run() -> void:
	var material := load("res://scripts/kotlin_material_properties_probe.kt").new() as Material
	if material == null:
		print("MATERIAL_PROPERTIES failure=instantiate")
		quit(1)
		return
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
	quit(0 if hidden and pass_only and priority_only and serialized_pass and serialized_priority and cleared and released else 1)
