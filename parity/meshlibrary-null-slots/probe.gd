extends SceneTree

const SOURCE := "res://scripts/kotlin_meshlibrary_null_slots.kt"
const ITEM := 17
const SIBLING := 18

class StockRelay extends Node:
	func set_assets(library: MeshLibrary, id: int, mesh: Mesh, navigation: NavigationMesh, preview: Texture2D) -> void:
		library.set_item_mesh(id, mesh)
		library.set_item_navigation_mesh(id, navigation)
		library.set_item_preview(id, preview)

	func clear_assets(library: MeshLibrary, id: int) -> void:
		library.set_item_mesh(id, null)
		library.set_item_navigation_mesh(id, null)
		library.set_item_preview(id, null)

func _initialize() -> void:
	_probe.call_deferred()

func _assets(second: bool) -> Array[Resource]:
	var mesh: Mesh = SphereMesh.new() if second else BoxMesh.new()
	var navigation := NavigationMesh.new()
	navigation.agent_radius = 1.0 if second else 0.5
	var preview := PlaceholderTexture2D.new()
	preview.size = Vector2(32, 32) if second else Vector2(16, 16)
	return [mesh, navigation, preview]

func _matches(library: MeshLibrary, assets: Array[Resource]) -> bool:
	return library.get_item_mesh(ITEM) == assets[0] and library.get_item_navigation_mesh(ITEM) == assets[1] \
		and library.get_item_preview(ITEM) == assets[2]

func _install(host: Node, library: MeshLibrary, grid: GridMap, assets: Array[Resource]) -> bool:
	host.call("set_assets", library, ITEM, assets[0], assets[1], assets[2])
	var meshes := grid.get_meshes()
	return _matches(library, assets) and meshes.size() == 2 and meshes[1] == assets[0]

func _cleared(library: MeshLibrary) -> bool:
	return library.get_item_mesh(ITEM) == null and library.get_item_navigation_mesh(ITEM) == null \
		and library.get_item_preview(ITEM) == null

func _metadata(library: MeshLibrary) -> bool:
	var shapes := library.get_item_shapes(ITEM)
	return library.get_item_list() == PackedInt32Array([ITEM, SIBLING]) \
		and library.get_item_name(ITEM) == "Wall choice" and library.get_item_category(ITEM) == &"Rooms" \
		and library.get_item_navigation_layers(ITEM) == 5 and shapes.size() == 2 and shapes[0] is BoxShape3D \
		and shapes[0].size == Vector3(2, 1, 1) and library.get_item_mesh(SIBLING) is CylinderMesh

func _reloaded(library: MeshLibrary, extension: String) -> bool:
	var filename := "res://meshlibrary-null-slots-%s.%s" % [OS.get_process_id(), extension]
	if ResourceSaver.save(library, filename) != OK:
		return false
	var copy := ResourceLoader.load(filename, "", ResourceLoader.CACHE_MODE_IGNORE) as MeshLibrary
	var removed := DirAccess.remove_absolute(filename) == OK
	return removed and copy != null and _cleared(copy) and _metadata(copy)

func _collect_wrappers() -> void:
	if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
		var host := Node.new()
		host.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _i in range(3):
			host.call("CollectWrappers")
			await process_frame
		host.free()
	await process_frame

func _resource_ids(assets: Array[Resource]) -> Array[int]:
	var ids: Array[int] = []
	for resource in assets:
		ids.append(resource.get_instance_id())
	return ids

func _gone(ids: Array[int]) -> bool:
	for id in ids:
		if is_instance_id_valid(id):
			return false
	return true

func _wait_released(ids: Array[int]) -> bool:
	await _collect_wrappers()
	for _i in range(24):
		if _gone(ids):
			return true
		await process_frame
	return _gone(ids)

func _probe() -> void:
	var host: Node
	if "--stock" in OS.get_cmdline_user_args():
		host = StockRelay.new()
	else:
		var script := load(SOURCE) as Script
		if script == null or not script.can_instantiate():
			quit(1)
			return
		host = Node.new()
		host.set_script(script)
	root.add_child(host)

	var library := MeshLibrary.new()
	library.create_item(ITEM)
	library.create_item(SIBLING)
	library.set_item_name(ITEM, "Wall choice")
	library.set_item_category(ITEM, &"Rooms")
	library.set_item_navigation_layers(ITEM, 5)
	var collision := BoxShape3D.new()
	collision.size = Vector3(2, 1, 1)
	library.set_item_shapes(ITEM, [collision, Transform3D.IDENTITY])
	library.set_item_mesh(SIBLING, CylinderMesh.new())
	var grid := GridMap.new()
	grid.mesh_library = library
	root.add_child(grid)
	grid.set_cell_item(Vector3i.ZERO, ITEM)
	var changes := [0]
	library.changed.connect(func(): changes[0] += 1)

	var first := _assets(false)
	var second := _assets(true)
	var prior_ids := _resource_ids(first)
	var ids := _resource_ids(second)
	var set := _install(host, library, grid, first)
	var replaced := _install(host, library, grid, second)
	first.clear()
	var old_released := await _wait_released(prior_ids)
	var invalid := true
	if host.has_method("reject_overwide"):
		invalid = host.call("reject_overwide", library, ITEM)
		var intact: bool = _matches(library, second) and changes[0] == 6
		print("MESHLIBRARY_NULL_SLOTS_NATIVE refused=", invalid, " intact=", intact)
		invalid = invalid and intact

	host.call("clear_assets", library, ITEM)
	var cleared := _cleared(library) and grid.get_meshes().is_empty() and grid.get_cell_item(Vector3i.ZERO) == ITEM
	var preserved := _metadata(library)
	var text := _reloaded(library, "tres")
	var binary := _reloaded(library, "res")
	second.clear()
	var current_released := await _wait_released(ids)
	var signaled: bool = changes[0] == 9
	grid.free()
	host.free()
	print("MESHLIBRARY_NULL_SLOTS_SHARED set=", set, " replaced=", replaced, " cleared=", cleared,
		" signaled=", signaled, " preserved=", preserved, " text=", text, " binary=", binary,
		" old_released=", old_released, " released=", current_released)
	var passed: bool = set and replaced and cleared and signaled and preserved and text and binary and old_released and current_released and invalid
	print("MESHLIBRARY_NULL_SLOTS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
