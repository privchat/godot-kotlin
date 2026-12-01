extends SceneTree


func _initialize() -> void:
	_probe.call_deferred()


func _probe() -> void:
	var cursor_script := load("res://scripts/kotlin_cursor_width.kt") as Script
	var layer_script := load("res://scripts/kotlin_layer_type_width.kt") as Script
	var cursor: Control = cursor_script.new() as Control
	var layer: TextureLayered = layer_script.new() as TextureLayered
	var point := Vector2(5, 7)
	cursor.mouse_default_cursor_shape = Control.CURSOR_CROSS
	cursor.call("kotlin_reply", Control.CURSOR_POINTING_HAND)
	var selected := cursor.get_cursor_shape(point) == Control.CURSOR_POINTING_HAND
	var arguments := cursor.get_cursor_shape(Vector2(7, 5)) == 16
	var layers := []
	for value in [TextureLayered.LAYERED_TYPE_2D_ARRAY, TextureLayered.LAYERED_TYPE_CUBEMAP,
			TextureLayered.LAYERED_TYPE_CUBEMAP_ARRAY]:
		layer.call("kotlin_reply", value)
		layers.append(layer.get_layered_type())
	var enum_values := layers == [0, 1, 2]
	var csharp := "--csharp" in OS.get_cmdline_user_args()
	var refused: Array[bool] = []
	if not csharp:
		for value in [2147483648, 4294967297, -2147483649, -4294967295]:
			cursor.call("kotlin_reply", value)
			refused.append(cursor.get_cursor_shape(point) == Control.CURSOR_CROSS)
		for value in [-1, 4294967297, -4294967295]:
			layer.call("kotlin_reply", value)
			refused.append(layer.get_layered_type() == TextureLayered.LAYERED_TYPE_2D_ARRAY)
	cursor.call("kotlin_reply", Control.CURSOR_DRAG)
	layer.call("kotlin_reply", TextureLayered.LAYERED_TYPE_CUBEMAP)
	var recovered := cursor.get_cursor_shape(point) == Control.CURSOR_DRAG and layer.get_layered_type() == 1
	var cursor_ref: WeakRef = weakref(cursor)
	var layer_ref: WeakRef = weakref(layer)
	cursor.free()
	layer = null
	if csharp:
		var gc := Node.new()
		gc.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _frame in range(3):
			gc.call("CollectWrappers")
			await process_frame
		gc.free()
	await process_frame
	var released := cursor_ref.get_ref() == null and layer_ref.get_ref() == null
	print("CURSOR_LAYER_WIDTHS_SHARED selected=", selected, " arguments=", arguments, " enum=", enum_values,
		" recovered=", recovered, " released=", released)
	print("CURSOR_LAYER_WIDTHS_REFUSALS ", "typed" if csharp else str(refused))
	var passed := selected and arguments and enum_values and recovered and released
	passed = passed and (csharp or refused.count(true) == 7)
	print("CURSOR_LAYER_WIDTHS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
