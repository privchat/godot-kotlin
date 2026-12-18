extends SceneTree

func _initialize() -> void:
	call_deferred("exercise")

func exercise() -> void:
	var cases := []
	for bits in [8, 16, 32]:
		for channels in ["R", "RG", "RGBA"]:
			for sign in ["UINT", "SINT"]:
				var name := ""
				for channel in channels:
					name += channel + str(bits)
				name += "_" + sign
				var key := "DATA_FORMAT_" + name
				if not ClassDB.class_has_integer_constant(&"RenderingDevice", key):
					push_error(key)
					quit(1)
					return
				var format := ClassDB.class_get_integer_constant(&"RenderingDevice", key)
				for shape: Vector3i in [Vector3i(17, 7, 1), Vector3i(3, 5, 17)]:
					var volume := shape.z > 1
					cases.append([name + ("_volume" if volume else "_array"), shape, 1 if volume else 2,
						5, false, format, channels.length() * bits / 8])
	var probe := load("res://mips.gd").new() as RefCounted
	var passed: bool = probe.run(root, "res://scripts/kotlin_texture_mip_readback.kt", true, cases)
	quit(0 if passed else 1)
