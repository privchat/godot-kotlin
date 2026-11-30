extends SceneTree

func _initialize() -> void:
	var image := Image.create_empty(2, 2, false, Image.FORMAT_RGBA8)
	image.set_pixel(4294967296, 0, Color.RED)
	var pixel_wrapped := image.get_pixel(0, 0) == Color.RED
	image.resize(4294967297, 1)
	var dimensions_wrapped := image.get_size() == Vector2i.ONE
	print("IMAGE_INT32_RAW_NATIVE pixel_wrapped=", pixel_wrapped, " dimensions_wrapped=", dimensions_wrapped)
	quit(0 if pixel_wrapped and dimensions_wrapped else 1)
