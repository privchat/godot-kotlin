extends SceneTree


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var host := SubViewportContainer.new()
	host.stretch = true
	host.position = Vector2(40, 30)
	root.add_child(host)
	var view := SubViewport.new()
	host.add_child(view)
	var fixed := "--fixed" in OS.get_cmdline_user_args()
	var passed := true
	for data in [Vector3i(320, 160, 4), Vector3i(323, 163, 4), Vector3i(362, 180, 3),
			Vector3i(360, 182, 3), Vector3i(361, 181, 1)]:
		host.size = Vector2(data.x, data.y)
		host.stretch_shrink = data.z
		await process_frame
		var pos := view.get_screen_transform() * Vector2(view.size)
		var delta := host.position + host.size - root.get_screen_transform().affine_inverse() * pos
		var expected := Vector2.ZERO if fixed else Vector2(data.x % data.z, data.y % data.z)
		print("PROJECTION case=", data, " target=", view.size, " missing=", delta)
		passed = passed and delta.distance_to(expected) < 0.001
	host.free()
	quit(0 if passed else 1)
