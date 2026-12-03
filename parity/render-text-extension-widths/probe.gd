extends SceneTree


func _initialize() -> void:
	_probe.call_deferred()


func _probe() -> void:
	var render_script := load("res://scripts/kotlin_render_scene_width.kt") as Script
	var text_script := load("res://scripts/kotlin_text_run_width.kt") as Script
	var render: RenderSceneData = render_script.new() as RenderSceneData
	var text: TextServer = text_script.new() as TextServer
	var primary := TextServerManager.get_primary_interface()
	var shaped := primary.create_shaped_text()
	var index := 4294967303
	var view_values: Array[int] = []
	var size_values: Array[int] = []
	var direction_values: Array[int] = []
	for value in [2, 0, 2147483648, 4294967295]:
		render.call("kotlin_reply", value)
		view_values.append(render.get_view_count())
	for value in [23, 0, -2147483648, 2147483647]:
		text.call("kotlin_reply", shaped, value)
		size_values.append(text.shaped_get_run_font_size(shaped, index))
	for value in [TextServer.DIRECTION_AUTO, TextServer.DIRECTION_LTR, TextServer.DIRECTION_RTL, TextServer.DIRECTION_INHERITED]:
		text.call("kotlin_direction", value)
		direction_values.append(text.shaped_get_run_direction(shaped, index))
	var directions := direction_values == [0, 1, 2, 3]
	var views := view_values == [2, 0, 2147483648, 4294967295]
	var sizes := size_values == [23, 0, -2147483648, 2147483647]
	var arguments := shaped.is_valid() and text.shaped_get_run_font_size(shaped, 7) == 0 \
		and text.shaped_get_run_font_size(RID(), index) == 0 \
		and text.shaped_get_run_direction(shaped, 7) == TextServer.DIRECTION_LTR \
		and text.shaped_get_run_direction(RID(), index) == TextServer.DIRECTION_LTR
	var failures := 0
	var csharp := "--csharp" in OS.get_cmdline_user_args()
	if not csharp:
		var refused: Array[bool] = []
		for value in [-1, 4294967297, -4294967295]:
			render.call("kotlin_reply", value)
			refused.append(render.get_view_count() == 0)
		for value in [2147483648, 4294967297, -2147483649, -4294967295]:
			text.call("kotlin_reply", shaped, value)
			refused.append(text.shaped_get_run_font_size(shaped, index) == 0)
		for value in [-1, 4, 4294967298, -4294967294]:
			text.call("kotlin_direction", value)
			refused.append(text.shaped_get_run_direction(shaped, index) == TextServer.DIRECTION_LTR)
		print("RENDER_TEXT_WIDTHS_REFUSALS ", refused)
		for result in refused:
			failures += int(not result)
	else:
		print("RENDER_TEXT_WIDTHS_REFUSALS typed")
	render.call("kotlin_reply", 3)
	text.call("kotlin_reply", shaped, 19)
	text.call("kotlin_direction", TextServer.DIRECTION_RTL)
	var recovered := render.get_view_count() == 3 and text.shaped_get_run_font_size(shaped, index) == 19 \
		and text.shaped_get_run_direction(shaped, index) == TextServer.DIRECTION_RTL
	var text_ref: WeakRef = weakref(text)
	var render_ref: WeakRef = weakref(render)
	render.free()
	text = null
	primary.free_rid(shaped)
	if csharp:
		var gc := Node.new()
		gc.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _frame in range(3):
			gc.call("CollectWrappers")
			await process_frame
		gc.free()
	await process_frame
	var released: bool = text_ref.get_ref() == null and render_ref.get_ref() == null
	print("RENDER_TEXT_WIDTHS_SHARED views=", views, " sizes=", sizes, " directions=", directions, " arguments=", arguments,
		" recovered=", recovered, " released=", released)
	failures += int(not views or not sizes or not directions or not arguments or not recovered or not released)
	print("RENDER_TEXT_WIDTHS_RESULT failures=", failures)
	quit(0 if failures == 0 else 1)
