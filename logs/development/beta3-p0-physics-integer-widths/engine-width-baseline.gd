extends SceneTree

func _initialize() -> void:
	var body := StaticBody2D.new()
	var query := PhysicsRayQueryParameters3D.new()
	var wide := 0x100000000
	body.collision_layer = 0xffffffff
	query.collision_mask = 0xffffffff
	body.call("set_collision_layer", wide + 9)
	query.call("set_collision_mask", wide + 5)
	var layers := body.collision_layer == 9
	var mask := query.collision_mask == 5
	print("PHYSICS_ENGINE_WIDTH_BASELINE layer_truncated=", layers, " mask_truncated=", mask)
	body.free()
	quit(0 if layers and mask else 1)
