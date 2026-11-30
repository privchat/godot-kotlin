extends SceneTree

func _initialize() -> void:
	var canvas := Node2D.new()
	var camera := Camera3D.new()
	var wide := 0x100000000
	canvas.z_index = -3
	camera.cull_mask = 0xffffffff
	canvas.call("set_z_index", wide + 3)
	camera.call("set_cull_mask", wide + 7)
	var signed_truncated := canvas.z_index == 3
	var unsigned_truncated := camera.cull_mask == 7
	print("RENDERING_ENGINE_WIDTH_BASELINE signed_truncated=", signed_truncated, " unsigned_truncated=", unsigned_truncated)
	canvas.free()
	camera.free()
	quit(0 if signed_truncated and unsigned_truncated else 1)
