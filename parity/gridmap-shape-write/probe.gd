extends SceneTree

class LocalRelay:
	extends Node

	func put_two(library: MeshLibrary, id: int, first: Shape3D, first_transform: Transform3D,
			second: Shape3D, second_transform: Transform3D) -> bool:
		library.set_item_shapes(id, [first, first_transform, second, second_transform])
		return true

	func put_one(library: MeshLibrary, id: int, shape: Shape3D, transform: Transform3D) -> bool:
		library.set_item_shapes(id, [shape, transform])
		return true

	func clear_item(library: MeshLibrary, id: int) -> bool:
		library.set_item_shapes(id, [])
		return true

const ITEM := 11
const SIBLING := 21
const CELL := Vector3i(1, 0, 0)
const PEER_CELL := Vector3i(5, 0, 0)

func _initialize() -> void:
	call_deferred("_run")

func _box() -> BoxShape3D:
	var shape := BoxShape3D.new()
	shape.size = Vector3(0.6, 0.7, 0.8)
	return shape

func _ray_at(grid: GridMap, point: Vector3) -> bool:
	var ray := PhysicsRayQueryParameters3D.create(point + Vector3.UP * 2, point + Vector3.DOWN * 2)
	var hit := grid.get_world_3d().direct_space_state.intersect_ray(ray)
	return hit.get("collider") == grid

func _settle() -> void:
	for _frame in range(3):
		await physics_frame
		await process_frame

func _run() -> void:
	var relay: Node
	if "--stock" in OS.get_cmdline_user_args():
		relay = LocalRelay.new()
	else:
		var script := load("res://scripts/kotlin_gridmap_shape_write.kt")
		if script == null or not script.can_instantiate():
			quit(1)
			return
		relay = script.new()
	root.add_child(relay)
	var library := MeshLibrary.new()
	library.create_item(ITEM)
	library.create_item(SIBLING)
	library.set_item_name(ITEM, "placed geometry")
	library.set_item_name(SIBLING, "sibling")
	var grid := GridMap.new()
	grid.cell_size = Vector3(4, 4, 4)
	grid.mesh_library = library
	grid.set_cell_item(CELL, ITEM)
	grid.set_cell_item(PEER_CELL, SIBLING)
	root.add_child(grid)
	var first := _box()
	var second := SphereShape3D.new()
	second.radius = 0.45
	var replacement := _box()
	var sibling := _box()
	var ids := [first.get_instance_id(), second.get_instance_id(), replacement.get_instance_id()]
	var p := Transform3D(Basis.IDENTITY, Vector3(-1, 0, 0))
	var q := Transform3D(Basis.IDENTITY, Vector3(1, 0, 0))
	var r := Transform3D(Basis.IDENTITY, Vector3(0, 0, 1))
	library.set_item_shapes(SIBLING, [sibling, Transform3D.IDENTITY])
	var changes := [0]
	library.changed.connect(func() -> void: changes[0] += 1)
	var written: bool = relay.call("put_two", library, ITEM, first, p, second, q)
	await _settle()
	var origin := grid.map_to_local(CELL)
	var peer := grid.map_to_local(PEER_CELL)
	var positioned := library.get_item_shapes(ITEM) == [first, p, second, q] \
		and _ray_at(grid, origin + p.origin) and _ray_at(grid, origin + q.origin) and not _ray_at(grid, origin + r.origin)
	var rejected := true
	if relay.has_method("reject_invalid"):
		var refused: bool = relay.call("reject_invalid", library, ITEM, first, p, BoxMesh.new())
		var intact: bool = library.get_item_shapes(ITEM) == [first, p, second, q] and changes[0] == 1
		rejected = refused and intact
		print("GRIDMAP_SHAPE_WRITE_NATIVE refused=", refused, " intact=", intact)
	var replaced: bool = relay.call("put_one", library, ITEM, replacement, r)
	await _settle()
	replaced = replaced and library.get_item_shapes(ITEM) == [replacement, r] and _ray_at(grid, origin + r.origin) \
		and not _ray_at(grid, origin + p.origin) and not _ray_at(grid, origin + q.origin)
	var saved := _roundtrip(library, r)
	var cleared: bool = relay.call("clear_item", library, ITEM)
	await _settle()
	cleared = cleared and library.get_item_shapes(ITEM).is_empty() and not _ray_at(grid, origin + r.origin)
	var preserved := grid.get_cell_item(CELL) == ITEM and grid.get_cell_item(PEER_CELL) == SIBLING \
		and library.get_item_name(ITEM) == "placed geometry" and _ray_at(grid, peer)
	var signaled: bool = changes[0] == 3
	first = null
	second = null
	replacement = null
	if relay.has_method("settle_managed_references"):
		relay.call("settle_managed_references")
	var released := false
	for _frame in range(8):
		await process_frame
		released = not is_instance_id_valid(ids[0]) and not is_instance_id_valid(ids[1]) and not is_instance_id_valid(ids[2])
		if released:
			break
	var failures := 0 if written and positioned and rejected and replaced and cleared and saved and preserved and signaled and released else 1
	print("GRIDMAP_SHAPE_WRITE written=", written, " positioned=", positioned, " replaced=", replaced,
		" cleared=", cleared, " saved=", saved, " preserved=", preserved, " signaled=", signaled, " released=", released)
	print("GRIDMAP_SHAPE_WRITE_RESULT failures=", failures)
	quit(failures)

func _roundtrip(library: MeshLibrary, transform: Transform3D) -> bool:
	for extension in ["tres", "res"]:
		var path := "user://gridmap-shape-write.%s" % extension
		if ResourceSaver.save(library, path) != OK:
			return false
		var copy := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) as MeshLibrary
		DirAccess.remove_absolute(path)
		if copy == null:
			return false
		var shapes := copy.get_item_shapes(ITEM)
		if shapes.size() != 2 or not shapes[0] is BoxShape3D or shapes[1] != transform \
				or copy.get_item_shapes(SIBLING).size() != 2:
			return false
	return true
