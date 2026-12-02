extends SceneTree

const SCRIPT := "res://scripts/kotlin_tile_map_region_snapshots.kt"
const AREA := Rect2i(-5, -2, 3, 2)
const DESTINATION := Vector2i(10, 8)
const SCENE_OFFSET := Vector2i(2, 1)
const ATLAS_FLAGS := TileSetAtlasSource.TRANSFORM_FLIP_H | TileSetAtlasSource.TRANSFORM_TRANSPOSE
const SCENE_FLAGS := TileSetAtlasSource.TRANSFORM_FLIP_V
const ROWS := ["0,0:7:ATLAS:0,0:20483", "2,1:9:SCENES:0,0:8197"]

func _initialize() -> void:
	run.call_deferred()


func scene_tile() -> PackedScene:
	var marker := Node2D.new()
	marker.name = "RegionSceneMarker"
	marker.set_meta(&"region_snapshot_marker", 142)
	var packed := PackedScene.new()
	packed.pack(marker)
	marker.free()
	return packed


func make_atlas() -> TileSetAtlasSource:
	var source := TileSetAtlasSource.new()
	var image := Image.create_empty(32, 16, false, Image.FORMAT_RGBA8)
	image.fill(Color.AQUAMARINE)
	source.texture = ImageTexture.create_from_image(image)
	source.texture_region_size = Vector2i(16, 16)
	source.create_tile(Vector2i.ZERO)
	source.create_tile(Vector2i(1, 0))
	return source


func make_layer(wrong_kind: bool = false) -> TileMapLayer:
	var tiles := TileSet.new()
	tiles.tile_size = Vector2i(16, 16)
	tiles.add_custom_data_layer()
	tiles.set_custom_data_layer_name(0, "slot_tag")
	tiles.set_custom_data_layer_type(0, TYPE_STRING)
	var atlas := make_atlas()
	tiles.add_source(atlas, 7)
	atlas.create_alternative_tile(Vector2i.ZERO, 3)
	atlas.get_tile_data(Vector2i.ZERO, 3).set_custom_data("slot_tag", "author-142")
	if wrong_kind:
		var impostor := make_atlas()
		impostor.create_alternative_tile(Vector2i.ZERO, 5)
		tiles.add_source(impostor, 9)
	else:
		var scenes := TileSetScenesCollectionSource.new()
		scenes.create_scene_tile(scene_tile(), 5)
		tiles.add_source(scenes, 9)
	var layer := TileMapLayer.new()
	layer.tile_set = tiles
	root.add_child(layer)
	return layer


func scene_installed(layer: TileMapLayer, cell: Vector2i) -> bool:
	layer.update_internals()
	for child in layer.get_children():
		if child is Node2D and child.get_meta(&"region_snapshot_marker", 0) == 142:
			return child.position.is_equal_approx(layer.map_to_local(cell)) and child.transform.determinant() < 0.0
	return false


func source_capture(actor: Resource) -> Dictionary:
	var layer := make_layer()
	var refs := [weakref(layer.tile_set), weakref(layer.tile_set.get_source(7)), weakref(layer.tile_set.get_source(9))]
	var id := layer.get_instance_id()
	layer.set_cell(AREA.position, 7, Vector2i.ZERO, 3 | ATLAS_FLAGS)
	layer.set_cell(AREA.position + SCENE_OFFSET, 9, Vector2i.ZERO, 5 | SCENE_FLAGS)
	var atlas: bool = layer.get_cell_tile_data(AREA.position).get_custom_data("slot_tag") == "author-142" \
		and layer.is_cell_flipped_h(AREA.position) and layer.is_cell_transposed(AREA.position)
	var scene := scene_installed(layer, AREA.position + SCENE_OFFSET)
	var budget: bool = actor.call("query_size", id, Rect2i(100,100,4096,1)) == 4096 \
		and actor.call("query_size", id, Rect2i(100,100,4097,1)) == -1 \
		and actor.call("query_size", id, Rect2i(32767,0,1,1)) == 1 \
		and actor.call("query_size", id, Rect2i(32767,0,2,1)) == -1 \
		and actor.call("query_size", id, Rect2i(-32769,0,1,1)) == -1 \
		and actor.call("query_size", id, Rect2i(0,0,-1,1)) == -1 \
		and actor.call("query_size", id, Rect2i(0,0,0,32768)) == 0
	var captured: bool = actor.call("capture", id, AREA) == true and actor.call("rows") == ROWS
	layer.set_cell(AREA.position, 7, Vector2i(1,0), 0)
	layer.set_cell(AREA.position + SCENE_OFFSET, 19, Vector2i.ZERO, 3)
	var refused: bool = actor.call("capture", id, AREA) == false and actor.call("rows") == ROWS
	layer.free()
	return {"atlas": atlas, "scene": scene, "budget": budget, "captured": captured, "refused": refused,
		"detached": not is_instance_id_valid(id) and actor.call("paste", id, DESTINATION, "captured") == false, "refs": refs}


func legacy_width() -> bool:
	var raw := TileMapLayer.new()
	raw.set_cell(Vector2i.ZERO, 65543, Vector2i(65536, 0), 65539)
	var aliases := raw.get_cell_source_id(Vector2i.ZERO) == 7 \
		and raw.get_cell_atlas_coords(Vector2i.ZERO) == Vector2i.ZERO and raw.get_cell_alternative_tile(Vector2i.ZERO) == 3
	raw.free()
	return aliases


func shape_here(layer: TileMapLayer, at: Vector2i) -> bool:
	var hole := at + Vector2i(1,0)
	var scene_cell := at + SCENE_OFFSET
	return layer.get_cell_source_id(at) == 7 and layer.get_cell_atlas_coords(at) == Vector2i.ZERO \
		and layer.get_cell_alternative_tile(at) == (3 | ATLAS_FLAGS) and layer.get_cell_source_id(hole) == -1 \
		and layer.get_cell_source_id(scene_cell) == 9 and layer.get_cell_alternative_tile(scene_cell) == (5 | SCENE_FLAGS) \
		and layer.get_cell_tile_data(at).get_custom_data("slot_tag") == "author-142" and scene_installed(layer, scene_cell)


func refusal_cases(actor: Resource, layer: TileMapLayer) -> Dictionary:
	var id := layer.get_instance_id()
	var before := layer.tile_map_data
	var refused := true
	for scenario in ["duplicate", "offset", "wide_source", "wide_atlas", "wide_alternative", "missing_source", "missing_tile", "budget"]:
		refused = actor.call("paste", id, DESTINATION, scenario) == false and layer.tile_map_data == before and refused
	refused = actor.call("paste", id, Vector2i(32766,0), "captured") == false and layer.tile_map_data == before and refused
	var worker := Thread.new()
	var threaded := worker.start(func(): return actor.call("paste", id, DESTINATION, "captured")) == OK
	if threaded:
		threaded = worker.wait_to_finish() == false and layer.tile_map_data == before
	var wrong := make_layer(true)
	wrong.set_cell(DESTINATION + Vector2i(1,0), 7, Vector2i(1,0), 0)
	var previous := wrong.tile_map_data
	var capable := wrong.tile_set.get_source(9).has_alternative_tile(Vector2i.ZERO, 5 | SCENE_FLAGS)
	var wrong_class: bool = capable and actor.call("paste", wrong.get_instance_id(), DESTINATION, "captured") == false \
		and wrong.tile_map_data == previous
	wrong.free()
	return {"invalid": refused, "threaded": threaded, "wrong_class": wrong_class}


func persisted(layer: TileMapLayer, suffix: String) -> bool:
	var packed := PackedScene.new()
	var path: String = get_script().resource_path.get_base_dir().path_join("tile_map_region_snapshot." + suffix)
	if packed.pack(layer) != OK or ResourceSaver.save(packed, path) != OK:
		return false
	var retrieved := ResourceLoader.load(path, "PackedScene", ResourceLoader.CACHE_MODE_IGNORE) as PackedScene
	DirAccess.remove_absolute(path)
	if retrieved == null:
		return false
	var replay := retrieved.instantiate() as TileMapLayer
	root.add_child(replay)
	var ok := shape_here(replay, DESTINATION) and replay.get_cell_source_id(DESTINATION - Vector2i.ONE) == 7
	replay.free()
	return ok


func release_refs(refs: Array) -> bool:
	for attempt in 10:
		if refs.all(func(reference: WeakRef): return reference.get_ref() == null):
			return true
		if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
			var gc := Node.new()
			gc.set_script(load("res://scripts/BuildProfileLifetime.cs"))
			gc.call("CollectWrappers")
			gc.free()
		await process_frame
	return refs.all(func(reference: WeakRef): return reference.get_ref() == null)


func run() -> void:
	var script := load(SCRIPT) as Script
	var actor := script.new() as Resource if script and script.can_instantiate() else null
	if actor == null:
		print("TILE_MAP_REGION_SNAPSHOTS_RESULT failures=1")
		quit(1)
		return
	var source := source_capture(actor)
	var detached: bool = await release_refs(source.refs) and source.detached and actor.call("rows") == ROWS
	var direct := legacy_width()
	var layer := make_layer()
	var id := layer.get_instance_id()
	var outside := DESTINATION - Vector2i.ONE
	layer.set_cell(outside, 7, Vector2i(1,0), 0)
	layer.set_cell(DESTINATION + Vector2i(1,0), 7, Vector2i(1,0), 0)
	var negative := refusal_cases(actor, layer)
	var applied: bool = actor.call("paste", id, DESTINATION, "captured") == true and shape_here(layer, DESTINATION) \
		and layer.get_cell_source_id(outside) == 7
	var text := persisted(layer, "tscn")
	var binary := persisted(layer, "scn")
	var cleared: bool = actor.call("paste", id, DESTINATION, "empty") == true and layer.get_used_cells() == [outside]
	layer.update_internals()
	await process_frame
	cleared = cleared and layer.get_children().is_empty()
	var final_refs := [weakref(actor), weakref(layer.tile_set), weakref(layer.tile_set.get_source(7))]
	layer.free()
	actor = null
	var cleanup := await release_refs(final_refs) and not is_instance_id_valid(id)
	var passed: bool = source.atlas and source.scene and source.budget and source.captured and source.refused \
		and detached and direct and negative.invalid and negative.threaded and negative.wrong_class \
		and applied and text and binary and cleared and cleanup
	print("TILE_MAP_REGION_SNAPSHOTS_SHARED atlas=", source.atlas, " scene=", source.scene, " budget=", source.budget,
		" captured=", source.captured, " refused_read=", source.refused, " detached=", detached,
		" legacy=", direct, " invalid=", negative.invalid, " threaded=", negative.threaded,
		" wrong_class=", negative.wrong_class, " applied=", applied, " text=", text, " binary=", binary,
		" cleared=", cleared, " cleanup=", cleanup)
	print("TILE_MAP_REGION_SNAPSHOTS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
