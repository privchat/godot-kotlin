extends SceneTree

const FIXTURE := "@SCRIPT@"

func _initialize() -> void:
	verify.call_deferred()

func export_slices(images: Array[Image], round_: int) -> bool:
	if images.size() != 2:
		return false
	for index in images.size():
		var image := images[index]
		var color := Color.RED if index == 0 else Color.LIME
		if image.get_size() != Vector2i(4, 2) or image.get_format() != Image.FORMAT_RGBA8 or image.get_pixel(0, 0) != color:
			return false
		var file := "res://volume_%d_%d.png" % [round_, index]
		if image.save_png(file) != OK:
			return false
		var loaded := Image.load_from_file(file)
		if loaded == null or loaded.get_size() != image.get_size() or loaded.get_pixel(0, 0) != color:
			return false
	return true

func verify() -> void:
	var texture := load(FIXTURE).new() as Texture3D
	if texture == null:
		quit(1)
		return
	var texture_id := texture.get_instance_id()
	var failures := 0
	for round_ in 3:
		var declined := round_ == 1
		texture.call("configure_slices", int(declined))
		var slices := texture.get_data()
		var ids: Variant = texture.call("slice_ids")
		if texture.has_method("release_authored_slices"):
			texture.call("release_authored_slices")
		var typed := slices.is_typed() and slices.get_typed_builtin() == TYPE_OBJECT and slices.get_typed_class_name() == &"Image"
		var expected_size := 0 if declined else 2
		var artifact := slices.is_empty() if declined else export_slices(slices, round_)
		var valid_ids: bool = ids.size() == 2 and ids[0] != ids[1]
		var independently_live := valid_ids
		if not declined:
			for id: int in ids:
				independently_live = independently_live and is_instance_id_valid(id)
		slices.clear()
		var released := valid_ids
		for id: int in ids:
			released = released and not is_instance_id_valid(id)
		var texture_active := is_instance_id_valid(texture_id) and texture.get_width() == 4 and texture.get_depth() == 2
		var passed := typed and artifact and independently_live and released and texture_active
		failures += int(not passed)
		print("TEXTURE_VOLUME_HANDOFF_ROUND round=", round_, " requested=", expected_size,
			" typed=", typed, " artifact=", artifact, " caller_live=", independently_live,
			" released=", released, " texture_active=", texture_active)
	if texture.has_method("ReleaseManagedReference"):
		texture.call("ReleaseManagedReference")
	texture = null
	var disposed := not is_instance_id_valid(texture_id)
	failures += int(not disposed)
	print("TEXTURE_VOLUME_HANDOFF_END disposed=", disposed)
	print("TEXTURE_VOLUME_HANDOFF_RESULT failures=", failures)
	quit(1 if failures else 0)
