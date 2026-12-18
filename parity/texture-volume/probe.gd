extends SceneTree

func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	var volume := load("res://scripts/kotlin_texture_volume_probe.kt").new() as Texture3D
	var layered := load("res://scripts/kotlin_texture_layered_probe.kt").new() as TextureLayered
	if volume == null or layered == null:
		print("TEXTURE_VOLUME instantiation failed")
		quit(1)
		return
	var placeholder := volume.create_placeholder() as PlaceholderTexture3D
	var slices := volume.get_data()
	var valid_volume := (
		volume.get_format() == Image.FORMAT_RGBA8 and not volume.has_mipmaps()
		and placeholder != null and placeholder.size == Vector3i(4, 2, 2) and slices.size() == 2 and slices.is_typed() and slices.get_typed_class_name() == &"Image"
		and slices[0] != null and slices[1] != null
		and slices[0].get_size() == Vector2i(4, 2) and slices[1].get_size() == Vector2i(4, 2)
		and slices[0].get_pixel(0, 0) == Color.RED and slices[1].get_pixel(0, 0) == Color.LIME
	)
	var face0 := layered.get_layer_data(0)
	var face5 := layered.get_layer_data(5)
	var valid_layered := (
		layered.get_layered_type() == TextureLayered.LAYERED_TYPE_CUBEMAP
		and layered.get_layers() == 6 and layered.get_width() == 4 and layered.get_height() == 4
		and layered.get_format() == Image.FORMAT_RGBA8 and not layered.has_mipmaps()
		and face0 != null and face5 != null and face0.get_size() == Vector2i(4, 4) and face5.get_size() == Vector2i(4, 4)
		and face0.get_pixel(0, 0) == Color.BLUE and face5.get_pixel(0, 0) == Color.YELLOW
	)
	var refused := layered.get_layer_data(-1) == null and layered.get_layer_data(6) == null
	var volume_ref: WeakRef = weakref(volume)
	var layered_ref: WeakRef = weakref(layered)
	volume = null
	layered = null
	var detached := (
		valid_volume and valid_layered and slices[1].get_pixel(0, 0) == Color.LIME
		and face5.get_pixel(0, 0) == Color.YELLOW
	)
	var slice_ref: WeakRef = weakref(slices[1]) if not slices.is_empty() else null
	var image_ref: WeakRef = weakref(face5) if face5 != null else null
	slices.clear()
	face0 = null
	face5 = null
	placeholder = null
	if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
		# The managed array can keep a native Image reference until its wrapper finalizes.
		await process_frame
		var lifetime := Node.new()
		lifetime.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _i in range(3):
			lifetime.call("CollectWrappers")
			await process_frame
		lifetime.free()
	await process_frame
	var volume_released := volume_ref.get_ref() == null
	var layered_released := layered_ref.get_ref() == null
	var slice_released := slice_ref != null and slice_ref.get_ref() == null
	var image_released := image_ref != null and image_ref.get_ref() == null
	var released := volume_released and layered_released and slice_released and image_released
	print("TEXTURE_REFERENCES ", [volume_released, layered_released, slice_released, image_released])
	print("TEXTURE_VOLUME volume=", valid_volume, " layered=", valid_layered, " refused=", refused,
		" detached=", detached, " released=", released)
	quit(0 if valid_volume and valid_layered and refused and detached and released else 1)
