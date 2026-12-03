extends SceneTree

const SCRIPTS := ["kotlin_texture.kt", "kotlin_texture_layered_probe.kt", "kotlin_texture_volume_probe.kt"]
const MAX_FORMAT := Image.FORMAT_MAX
const WRAP := 4294967296
const FORMATS := [Image.FORMAT_L8, Image.FORMAT_RGBA8, MAX_FORMAT - 1, MAX_FORMAT]


func _initialize() -> void:
	_probe.call_deferred()


func _probe() -> void:
	var csharp := "--csharp" in OS.get_cmdline_user_args()
	var stock := Texture2D.new().get_format() == MAX_FORMAT
	var exact := true
	var recovered := true
	var ids: Array[int] = []
	var refusals: Array[bool] = []
	for source in SCRIPTS:
		var script := load("res://scripts/" + source) as Script
		if script == null or not script.can_instantiate():
			print("TEXTURE_FORMAT_ENUM_RESULT unavailable")
			quit(1)
			return
		var texture: Resource = script.new()
		ids.append(texture.get_instance_id())
		for format in FORMATS:
			texture.call("kotlin_set_fixture_format", format)
			exact = texture.get_format() == format and exact
		if not csharp:
			for invalid in [WRAP + 5, 5 - WRAP, -1, MAX_FORMAT + 1, 9223372036854775807]:
				texture.call("kotlin_set_fixture_format", invalid)
				refusals.append(texture.get_format() == MAX_FORMAT)
		texture.call("kotlin_set_fixture_format", Image.FORMAT_RGBA8)
		recovered = texture.get_format() == Image.FORMAT_RGBA8 and recovered
		if texture is TextureLayered:
			for kind in [TextureLayered.LAYERED_TYPE_2D_ARRAY, TextureLayered.LAYERED_TYPE_CUBEMAP,
					TextureLayered.LAYERED_TYPE_CUBEMAP_ARRAY]:
				texture.call("kotlin_set_fixture_layered_type", kind)
				exact = texture.get_layered_type() == kind and exact
			if not csharp:
				for invalid in [WRAP + 1, 1 - WRAP, -1, 3, -9223372036854775807 - 1, 9223372036854775807]:
					texture.call("kotlin_set_fixture_layered_type", invalid)
					refusals.append(texture.get_layered_type() == 0)
			texture.call("kotlin_set_fixture_layered_type", 1)
			recovered = texture.get_layered_type() == 1 and recovered
		texture = null
	if csharp:
		var gc := Node.new()
		gc.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _frame in range(3):
			gc.call("CollectWrappers")
			await process_frame
		gc.free()
	await process_frame
	var released := ids.all(func(id: int) -> bool: return not is_instance_id_valid(id))
	print("TEXTURE_FORMAT_ENUM_SHARED stock=", stock, " exact=", exact, " recovered=", recovered, " released=", released)
	print("TEXTURE_FORMAT_ENUM_REFUSALS ", "typed" if csharp else str(refusals))
	var passed := stock and exact and recovered and released and (csharp or refusals.count(true) == 21)
	print("TEXTURE_FORMAT_ENUM_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
