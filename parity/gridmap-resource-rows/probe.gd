extends SceneTree

const STORE := "res://scripts/gridmap_resource_rows_store.kt"
const SHAPE_OFFSET := Vector3(0.125, 0.25, 0.5)

func _initialize() -> void:
	run_probe.call_deferred()

func make_grid(library: MeshLibrary) -> GridMap:
	var grid := GridMap.new()
	root.add_child(grid)
	grid.cell_center_x = false
	grid.cell_center_y = false
	grid.cell_center_z = false
	grid.cell_size = Vector3(2, 2, 2)
	grid.mesh_library = library
	library.create_item(11)
	return grid

func populate(grid: GridMap, library: MeshLibrary, source: BoxMesh, shape: BoxShape3D) -> void:
	library.set_item_mesh(11, source)
	library.set_item_mesh_transform(11, Transform3D(Basis.IDENTITY, Vector3(0.25, 0.5, 0.75)))
	library.set_item_shapes(11, [shape, Transform3D(Basis.IDENTITY, SHAPE_OFFSET)])
	grid.set_cell_item(Vector3i(0, 0, 0), 11)
	grid.set_cell_item(Vector3i(1, 0, 0), 11)
	grid.set_cell_item(Vector3i(2, 0, 0), 12)

func stock_contract() -> bool:
	var direct: Array[String] = []
	for method: Dictionary in ClassDB.class_get_method_list(&"GridMapEditorPlugin", true):
		direct.append(String(method.name))
	direct.sort()
	var expected: Array[String] = ["clear_selection", "get_current_grid_map", "get_selected_cells",
		"get_selected_palette_item", "get_selection", "has_selection", "set_selected_palette_item", "set_selection"]
	var factory_only := direct == expected and not ClassDB.can_instantiate(&"GridMapEditorPlugin") 		and not ClassDB.class_exists(&"GridMapEditor")
	var library := MeshLibrary.new()
	var grid := make_grid(library)
	var empty := grid.get_meshes().is_empty() and grid.get_bake_meshes().is_empty() 		and library.get_item_shapes(11).is_empty()
	var source := BoxMesh.new()
	var shape := BoxShape3D.new()
	var source_id := source.get_instance_id()
	var shape_id := shape.get_instance_id()
	populate(grid, library, source, shape)
	await process_frame
	var meshes := grid.get_meshes()
	var source_pairs: bool = meshes.size() == 4 and meshes[0] is Transform3D and meshes[2] is Transform3D 		and meshes[1].get_instance_id() == source_id and meshes[3].get_instance_id() == source_id
	var transforms: Array[Vector3] = []
	if source_pairs:
		transforms = [meshes[0].origin, meshes[2].origin]
	source_pairs = source_pairs and Vector3(0.25, 0.5, 0.75) in transforms and Vector3(2.25, 0.5, 0.75) in transforms
	var shapes := library.get_item_shapes(11)
	var shape_pair: bool = shapes.size() == 2 and shapes[0].get_instance_id() == shape_id 		and shapes[1] == Transform3D(Basis.IDENTITY, SHAPE_OFFSET)
	grid.make_baked_meshes(false)
	var baked := grid.get_bake_meshes()
	var baked_pair: bool = baked.size() == 2 and baked[0] is ArrayMesh and baked[1] == Transform3D.IDENTITY 		and baked[0].get_surface_count() > 0
	var bake_id: int = baked[0].get_instance_id() if baked_pair else 0
	grid.clear_baked_meshes()
	var held_bake := bake_id != 0 and is_instance_id_valid(bake_id)
	baked.clear()
	var dropped_bake := bake_id != 0 and not is_instance_id_valid(bake_id)
	grid.free()
	library.clear()
	library = null
	source = null
	shape = null
	var held_source := is_instance_id_valid(source_id) and is_instance_id_valid(shape_id)
	meshes.clear()
	shapes.clear()
	var dropped_source := not is_instance_id_valid(source_id) and not is_instance_id_valid(shape_id)
	var alive := held_bake and dropped_bake and held_source and dropped_source
	print("GRIDMAP_STOCK_RESOURCE_ROWS factory_only=", factory_only, " empty=", empty, " source=", source_pairs,
		" baked=", baked_pair, " collision=", shape_pair, " strong_rows_release=", alive)
	return factory_only and empty and source_pairs and baked_pair and shape_pair and alive

func counter(state: String, name: String) -> int:
	var segment := state.get_slice(name + "=", 1)
	return int(segment.get_slice(" ", 0).get_slice("]", 0))

func kotlin_contract() -> bool:
	var store_script := load(STORE) as Script
	if store_script == null or not store_script.can_instantiate():
		return false
	var owner: Object = store_script.new()
	var ledger: Object = ClassDB.instantiate(&"KotlinScript")
	var initial: String = ledger.call(&"probe_state")
	var library := MeshLibrary.new()
	var grid := make_grid(library)
	var empty: bool = owner.call(&"verify_empty", grid.get_instance_id(), library.get_instance_id())
	var source := BoxMesh.new()
	var shape := BoxShape3D.new()
	var source_id := source.get_instance_id()
	var shape_id := shape.get_instance_id()
	populate(grid, library, source, shape)
	await process_frame
	grid.make_baked_meshes(false)
	var result: Variant = owner.call(&"capture_placements", grid.get_instance_id(), library.get_instance_id())
	var ids: Array = result if result is Array else []
	var bake_id: int = ids[1] if ids.size() == 3 else 0
	var identities: bool = ids.size() == 3 and ids[0] == source_id and ids[2] == shape_id and bake_id != source_id 		and bake_id != 0 and is_instance_id_valid(bake_id)
	grid.clear_baked_meshes()
	grid.free()
	library.clear()
	library = null
	source = null
	shape = null
	var retained := is_instance_id_valid(source_id) and is_instance_id_valid(bake_id) and is_instance_id_valid(shape_id)
	var captured: String = ledger.call(&"probe_state")
	var four_leases := counter(captured, "owned_open") - counter(initial, "owned_open") == 4
	var first: bool = owner.call(&"release_first_mesh") if identities else false
	var shared_after_first := is_instance_id_valid(source_id)
	var released: bool = owner.call(&"release_baked_mesh") if identities else false
	var baked_gone := not is_instance_id_valid(bake_id)
	owner.free()
	var dropped := not is_instance_id_valid(source_id) and not is_instance_id_valid(shape_id)
	var final: String = ledger.call(&"probe_state")
	var drained := counter(initial, "owned_live") == counter(final, "owned_live") and counter(final, "instances_alive") == 0
	print("GRIDMAP_KOTLIN_RESOURCE_ROWS empty=", empty, " exact_ids_and_transforms=", identities, " retained_after_engine_drop=", retained,
		" independent_shape_and_mesh_leases=", four_leases and first and shared_after_first,
		" explicit_bake_release=", released and baked_gone, " owner_cleanup=", dropped and drained)
	return empty and identities and retained and four_leases and first and shared_after_first and released and baked_gone and dropped and drained

func run_probe() -> void:
	var stock := await stock_contract()
	var kotlin := true
	if FileAccess.file_exists(STORE):
		kotlin = await kotlin_contract()
	print("GRIDMAP_RESOURCE_ROWS_RESULT display=", DisplayServer.get_name(), " failures=", int(not stock) + int(not kotlin))
	quit(int(not stock or not kotlin))
