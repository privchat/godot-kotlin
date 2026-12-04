extends SceneTree

class LocalRelay:
	extends Node

	func assign_physics(tiles: TileSet, value: PhysicsMaterial) -> void:
		tiles.set_physics_layer_physics_material(0, value)

	func assign_tile(tile: TileData, nav: NavigationPolygon, occluder: OccluderPolygon2D) -> void:
		tile.set_navigation_polygon(0, nav)
		tile.set_occluder_polygon(0, 1, occluder)
		tile.set_occluder(0, occluder)

const TARGET := Vector2i(1, 1)
const OTHER := Vector2i(4, 1)
const FIRST := Vector2i.ZERO
const SECOND := Vector2i.RIGHT
var outline := PackedVector2Array([Vector2(-6, -5), Vector2(5, -4), Vector2(4, 6), Vector2(-4, 3)])
const FLIP := TileSetAtlasSource.TRANSFORM_FLIP_H

func _initialize() -> void:
	call_deferred("_run")

func _polygon() -> NavigationPolygon:
	var result := NavigationPolygon.new()
	result.vertices = outline
	result.add_polygon(PackedInt32Array([0, 1, 2, 3]))
	return result

func _occluder() -> OccluderPolygon2D:
	var result := OccluderPolygon2D.new()
	result.polygon = outline
	return result

func _synchronized() -> void:
	for _frame in range(3):
		await physics_frame
		await process_frame

func _run() -> void:
	var relay: Node
	if "--stock" in OS.get_cmdline_user_args():
		relay = LocalRelay.new()
	else:
		var script := load("res://scripts/kotlin_tile_resource_slots.kt")
		if script == null or not script.can_instantiate():
			quit(1)
			return
		relay = script.new()
	root.add_child(relay)

	var texture := PlaceholderTexture2D.new()
	texture.size = Vector2(32, 16)
	var tiles := TileSet.new()
	tiles.add_physics_layer()
	tiles.add_navigation_layer()
	tiles.add_occlusion_layer()
	var source := TileSetAtlasSource.new()
	source.texture = texture
	var source_id := tiles.add_source(source)
	source.create_tile(FIRST)
	source.create_tile(SECOND)
	var tile := source.get_tile_data(FIRST, 0)
	var sibling := source.get_tile_data(SECOND, 0)
	tile.set_occluder_polygons_count(0, 2)
	tile.set_collision_polygons_count(0, 1)
	tile.set_collision_polygon_points(0, 0, outline)
	sibling.set_occluder_polygons_count(0, 1)
	var sibling_nav := _polygon()
	var sibling_occluder := _occluder()
	sibling.set_navigation_polygon(0, sibling_nav)
	sibling.set_occluder_polygon(0, 0, sibling_occluder)

	var material := PhysicsMaterial.new()
	material.friction = 0.31
	material.bounce = 0.42
	var nav := _polygon()
	var occluder := _occluder()
	relay.call("assign_physics", tiles, material)
	relay.call("assign_tile", tile, nav, occluder)
	var nav_transformed := tile.get_navigation_polygon(0, true)
	var occluder_transformed := tile.get_occluder_polygon(0, 1, true)
	var transformed := nav_transformed != null and nav_transformed != nav and nav_transformed.vertices != nav.vertices \
		and occluder_transformed != null and occluder_transformed != occluder and occluder_transformed.polygon != occluder.polygon
	var set_ok := tile.get_navigation_polygon(0) == nav and tile.get_occluder_polygon(0, 0) == occluder \
		and tile.get_occluder_polygon(0, 1) == occluder and tiles.get_physics_layer_physics_material(0) == material
	var ids := [material.get_instance_id(), nav.get_instance_id(), occluder.get_instance_id(),
		nav_transformed.get_instance_id(), occluder_transformed.get_instance_id()]
	var layer := TileMapLayer.new()
	layer.tile_set = tiles
	layer.set_cell(TARGET, source_id, FIRST, FLIP)
	layer.set_cell(OTHER, source_id, SECOND)
	root.add_child(layer)
	await _synchronized()
	var map := layer.get_navigation_map()
	var initial_regions := NavigationServer2D.map_get_regions(map)
	var initial_physics := _tile_body(layer, TARGET)
	var reached := initial_regions.size() == 2 and _physics_uses(initial_physics, 0.31, 0.42)

	var bounds := true
	if relay.has_method("reject_overwide"):
		var refused: bool = relay.call("reject_overwide", tiles, tile)
		var intact := tile.get_navigation_polygon(0) == nav and tile.get_occluder_polygon(0, 0) == occluder \
			and tile.get_occluder_polygon(0, 1) == occluder and tiles.get_physics_layer_physics_material(0) == material
		bounds = refused and intact
		print("TILE_RESOURCE_SLOTS_NATIVE refused=", refused, " intact=", intact)

	relay.call("assign_physics", tiles, null)
	relay.call("assign_tile", tile, null, null)
	await _synchronized()
	var remaining := NavigationServer2D.map_get_regions(map)
	var cleared := tiles.get_physics_layer_physics_material(0) == null and tile.get_navigation_polygon(0) == null \
		and tile.get_occluder_polygon(0, 0) == null and tile.get_occluder_polygon(0, 1) == null
	var invalidated := tile.get_navigation_polygon(0, true) == null and tile.get_occluder_polygon(0, 1, true) == null
	var preserved: bool = layer.get_used_cells().size() == 2 and layer.get_cell_atlas_coords(TARGET) == FIRST \
		and layer.get_cell_atlas_coords(OTHER) == SECOND and tile.get_occluder_polygons_count(0) == 2 \
		and tile.get_collision_polygon_points(0, 0) == outline \
		and sibling.get_navigation_polygon(0) == sibling_nav and sibling.get_occluder_polygon(0, 0) == sibling_occluder
	var refreshed := remaining.size() == 1 and initial_regions.has(remaining[0]) and _physics_uses(_tile_body(layer, TARGET), 1.0, 0.0)
	var saved := _roundtrip(tiles, source_id)
	material = null
	nav = null
	occluder = null
	nav_transformed = null
	occluder_transformed = null
	if relay.has_method("settle_managed_references"):
		relay.call("settle_managed_references")
	var released := false
	for _frame in range(8):
		await process_frame
		if _released(ids):
			released = true
			break
	var failures := 0 if set_ok and transformed and reached and cleared and invalidated and preserved and refreshed and saved and released and bounds else 1
	print("TILE_RESOURCE_SLOTS set=", set_ok, " transformed=", transformed, " active=", reached, " cleared=", cleared,
		" cache_cleared=", invalidated, " preserved=", preserved, " refreshed=", refreshed, " saved=", saved, " released=", released)
	print("TILE_RESOURCE_SLOTS_RESULT failures=", failures)
	quit(failures)

func _tile_body(layer: TileMapLayer, cell: Vector2i) -> RID:
	var center := layer.map_to_local(cell)
	var query := PhysicsRayQueryParameters2D.create(center + Vector2(0, -14), center + Vector2(0, 14))
	var hit := layer.get_world_2d().direct_space_state.intersect_ray(query)
	return hit.get("rid", RID())

func _physics_uses(body: RID, friction: float, bounce: float) -> bool:
	return body.is_valid() and is_equal_approx(PhysicsServer2D.body_get_param(body, PhysicsServer2D.BODY_PARAM_FRICTION), friction) \
		and is_equal_approx(PhysicsServer2D.body_get_param(body, PhysicsServer2D.BODY_PARAM_BOUNCE), bounce)

func _released(ids: Array) -> bool:
	for resource_id in ids:
		if is_instance_id_valid(resource_id):
			return false
	return true

func _roundtrip(tiles: TileSet, source_id: int) -> bool:
	for extension in ["tres", "res"]:
		var path := "user://tile-resource-slots.%s" % extension
		if ResourceSaver.save(tiles, path) != OK:
			return false
		var copied := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) as TileSet
		DirAccess.remove_absolute(path)
		if copied == null or copied.get_physics_layer_physics_material(0) != null:
			return false
		var atlas := copied.get_source(source_id) as TileSetAtlasSource
		var tile := atlas.get_tile_data(FIRST, 0)
		var sibling := atlas.get_tile_data(SECOND, 0)
		# Godot omits empty occluder entries when serializing the atlas source.
		if tile.get_navigation_polygon(0) != null or tile.get_occluder_polygons_count(0) != 0 \
				or sibling.get_navigation_polygon(0) == null or sibling.get_occluder_polygon(0, 0) == null:
			return false
	return true
