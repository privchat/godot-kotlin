extends SceneTree


func _initialize() -> void:
	_probe.call_deferred()


func _projection(scale: float) -> Projection:
	return Projection(Vector4(scale, 0.125, 0, 0), Vector4(-0.25, 2, 0.5, 0),
		Vector4(0, 0.25, 3, -1), Vector4(-0.5, 1, -2, 1))


func _render_data_defaults(data: RenderData) -> bool:
	return data.get_render_scene_buffers() == null and data.get_render_scene_data() == null \
		and not data.get_environment().is_valid() and not data.get_camera_attributes().is_valid()


func _probe_render_data(primary: TextServer, csharp: bool) -> Dictionary:
	var data_script := load("res://scripts/kotlin_render_data_probe.kt") as Script
	var data: RenderData = data_script.new() as RenderData
	var stock := RenderDataExtension.new()
	var defaults := _render_data_defaults(stock) and _render_data_defaults(data)
	stock.free()
	var buffers := RenderSceneBuffersExtension.new()
	var scene := RenderSceneDataExtension.new()
	var environment := primary.create_shaped_text()
	var camera := primary.create_shaped_text()
	var distinct_handles := environment != camera and primary.has(environment) and primary.has(camera)
	data.call("kotlin_offer", buffers, scene, environment, camera)
	var returned := data.get_render_scene_buffers()
	var dispatched := distinct_handles and returned == buffers and data.get_render_scene_data() == scene \
		and data.get_environment() == environment and data.get_camera_attributes() == camera
	var wrapper: bool = data.call("kotlin_verify_bound_getters") == true
	data.call("kotlin_offer", null, null, RID(), RID())
	var cleared := _render_data_defaults(data) and is_instance_valid(returned)
	var stale := true
	if not csharp:
		var discarded := RenderSceneDataExtension.new()
		data.call("kotlin_offer", null, discarded, RID(), RID())
		discarded.free()
		stale = _render_data_defaults(data)
	data.call("kotlin_offer", buffers, scene, environment, camera)
	var data_ref: WeakRef = weakref(data)
	var buffers_ref: WeakRef = weakref(buffers)
	var scene_ref: WeakRef = weakref(scene)
	data.free()
	buffers = null
	var preserved: bool = data_ref.get_ref() == null and buffers_ref.get_ref() == returned \
		and scene_ref.get_ref() == scene and primary.has(environment) and primary.has(camera)
	scene.free()
	returned = null
	primary.free_rid(environment)
	primary.free_rid(camera)
	var released := scene_ref.get_ref() == null and not primary.has(environment) and not primary.has(camera)
	return {"defaults": defaults, "dispatched": dispatched, "wrapper": wrapper, "cleared": cleared,
		"preserved": preserved, "released": released, "buffers_ref": buffers_ref, "stale": stale}


func _probe() -> void:
	var render_script := load("res://scripts/kotlin_render_scene_width.kt") as Script
	var text_script := load("res://scripts/kotlin_text_run_width.kt") as Script
	var render: RenderSceneData = render_script.new() as RenderSceneData
	var text: TextServer = text_script.new() as TextServer
	var primary := TextServerManager.get_primary_interface()
	var shaped := primary.create_shaped_text()
	# These are real RenderSceneData getters. A TextServer-owned RID is an opaque
	# handle for the bridge test, so no GPU uniform buffer is allocated or used.
	var stock := RenderSceneDataExtension.new()
	var defaults := stock.get_cam_transform() == Transform3D.IDENTITY \
		and stock.get_cam_projection() == Projection.IDENTITY and stock.get_view_count() == 0 \
		and stock.get_view_eye_offset(0) == Vector3.ZERO and stock.get_view_projection(0) == Projection.IDENTITY \
		and not stock.get_uniform_buffer().is_valid()
	var stock_ref: WeakRef = weakref(stock)
	stock.free()
	var expected_transform := Transform3D(Vector3(1, 0.25, -0.5), Vector3(0.75, 2, 0),
		Vector3(-0.125, 0.5, 3), Vector3(7, -8, 9))
	var camera := render.get_cam_transform() == expected_transform and render.get_cam_projection() == _projection(2)
	var eye_offsets := render.get_view_eye_offset(0) == Vector3(-0.25, 0.5, 1) \
		and render.get_view_eye_offset(4294967295) == Vector3(0.25, -0.5, -1) \
		and render.get_view_eye_offset(1) == Vector3.ZERO
	var view_projections := render.get_view_projection(0) == _projection(3) \
		and render.get_view_projection(4294967295) == _projection(4) \
		and render.get_view_projection(1) == _projection(1)
	var uniform_initially_empty := not render.get_uniform_buffer().is_valid()
	render.call("kotlin_offer_uniform", shaped)
	var uniform := uniform_initially_empty and primary.has(shaped) and render.get_uniform_buffer() == shaped
	render.call("kotlin_offer_uniform", RID())
	uniform = uniform and not render.get_uniform_buffer().is_valid() and primary.has(shaped)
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
	var data := _probe_render_data(primary, csharp)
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
		refused.append(data["stale"] == true)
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
	uniform = uniform and primary.has(shaped)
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
	var released: bool = text_ref.get_ref() == null and render_ref.get_ref() == null \
		and stock_ref.get_ref() == null and not primary.has(shaped) and data["released"] \
		and data["buffers_ref"].get_ref() == null
	print("RENDER_TEXT_WIDTHS_SHARED views=", views, " sizes=", sizes, " directions=", directions, " arguments=", arguments,
		" recovered=", recovered, " released=", released, " defaults=", defaults, " camera=", camera,
		" eye_offsets=", eye_offsets, " view_projections=", view_projections, " uniform=", uniform,
		" data_defaults=", data["defaults"], " data_dispatch=", data["dispatched"], " data_wrapper=", data["wrapper"],
		" data_cleared=", data["cleared"], " data_preserved=", data["preserved"])
	for result in [views, sizes, directions, arguments, recovered, released, defaults, camera, eye_offsets,
			view_projections, uniform, data["defaults"], data["dispatched"], data["wrapper"], data["cleared"], data["preserved"]]:
		failures += int(not result)
	print("RENDER_TEXT_WIDTHS_RESULT failures=", failures)
	quit(0 if failures == 0 else 1)
