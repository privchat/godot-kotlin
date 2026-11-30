extends SceneTree

func _initialize() -> void:
	var layer := TileMapLayer.new()
	var tiles := TileSet.new()
	tiles.add_physics_layer()
	layer.tile_set = tiles
	layer.y_sort_origin = -3
	tiles.set_physics_layer_collision_mask(0, 0xffffffff)
	var outside := 0x100000000
	layer.call("set_y_sort_origin", outside + 5)
	tiles.call("set_physics_layer_collision_mask", 0, outside + 9)
	var signed_truncated := layer.y_sort_origin == 5
	var unsigned_truncated := tiles.get_physics_layer_collision_mask(0) == 9
	print("TILE_ENGINE_INT_WIDTH_BASELINE signed_truncated=", signed_truncated,
		" unsigned_truncated=", unsigned_truncated)
	layer.free()
	quit(0 if signed_truncated and unsigned_truncated else 1)
