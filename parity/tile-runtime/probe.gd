extends SceneTree

func _initialize() -> void:
	_run.call_deferred()

func collision_at(x: int) -> bool:
	var ray := PhysicsRayQueryParameters2D.create(Vector2(x, -10), Vector2(x, 30))
	return not root.world_2d.direct_space_state.intersect_ray(ray).is_empty()

func _run() -> void:
	var script := load("res://scripts/kotlin_tile_runtime.kt") as Script
	var layer := TileMapLayer.new()
	layer.set_script(script)
	var mounted: bool = layer.has_method("kotlin_state") 		and layer.call("kotlin_state") == "script=KotlinTileRuntime"
	if not mounted:
		layer.free()
		print("TILE_RUNTIME_RESULT failures=1")
		quit(1)
		return

	var atlas := TileSetAtlasSource.new()
	atlas.texture = ImageTexture.create_from_image(Image.create_empty(16, 16, false, Image.FORMAT_RGBA8))
	atlas.texture_region_size = Vector2i(16, 16)
	atlas.create_tile(Vector2i.ZERO)
	var tiles := TileSet.new()
	tiles.tile_size = Vector2i(16, 16)
	tiles.add_physics_layer()
	tiles.set_physics_layer_collision_layer(0, 1)
	tiles.add_source(atlas, 0)
	var template := atlas.get_tile_data(Vector2i.ZERO, 0)
	template.add_collision_polygon(0)
	template.set_collision_polygon_points(0, 0,
		PackedVector2Array([Vector2(-6, -6), Vector2(6, -6), Vector2(6, 6), Vector2(-6, 6)]))
	var width_layer := TileMapLayer.new()
	width_layer.set_script(script)
	width_layer.tile_set = tiles
	var scene_source := TileSetScenesCollectionSource.new()
	var scene_root := Node2D.new()
	var packed_scene := PackedScene.new()
	var packed := packed_scene.pack(scene_root) == OK
	scene_root.free()
	var scene_id := scene_source.create_scene_tile(packed_scene, 0) if packed else -1
	var widths: bool = scene_id == 0 and width_layer.call("kotlin_tile_integer_widths", tiles, atlas, scene_source, template)
	width_layer.free()
	print("TILE_RUNTIME_INTEGER_WIDTHS valid_and_refused_without_mutation=", widths)
	layer.tile_set = tiles
	layer.set_cell(Vector2i(0, 0), 0, Vector2i.ZERO)
	layer.set_cell(Vector2i(1, 0), 0, Vector2i.ZERO)
	layer.call("kotlin_accept_tile", true)
	root.add_child(layer)
	layer.update_internals()
	var accepted: bool = layer.call("kotlin_tile_trace") == "true,true,true,true,true,false"
	for _i in range(3):
		await physics_frame
	var collisions := not collision_at(8) and collision_at(24)
	var unchanged := template.get_collision_polygons_count(0) == 1 		and layer.get_cell_tile_data(Vector2i.ZERO) == template

	layer.enabled = false
	layer.update_internals()
	var cleanup_notice: bool = String(layer.call("kotlin_tile_trace")).ends_with(",true")
	layer.call("kotlin_accept_tile", false)
	layer.enabled = true
	layer.update_internals()
	var declined: bool = layer.call("kotlin_tile_trace") == "true,false,false,false,false,false"
	for _i in range(3):
		await physics_frame
	var restored := collision_at(8) and collision_at(24)
	var id := layer.get_instance_id()
	layer.free()
	for _i in range(3):
		await physics_frame
	var removed := not is_instance_id_valid(id) and not collision_at(8) and not collision_at(24)
	var passed := widths and mounted and accepted and collisions and unchanged and cleanup_notice 		and declined and restored and removed
	print("TILE_RUNTIME mounted=", mounted, " accepted=", accepted, " collisions=", collisions,
		" unchanged=", unchanged, " cleanup_notice=", cleanup_notice, " declined=", declined,
		" restored=", restored, " removed=", removed)
	print("TILE_RUNTIME_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
