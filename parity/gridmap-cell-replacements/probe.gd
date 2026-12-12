@tool
extends EditorPlugin

const CALLBACK := "res://scripts/kotlin_grid_map_replacement_probe.kt"
const MAIN_ID := &"fixture.replace"
const STALE_ID := &"fixture.expired"
const MENU_LABEL := "Replace painted cells"
var failures := 0

func _enter_tree() -> void:
	_run.call_deferred()

func _frames(count: int) -> void:
	for frame in count:
		await get_tree().process_frame

func _check(condition: bool, message: String) -> void:
	if not condition:
		failures += 1
		print("GRIDMAP_REGISTRY_FAIL ", message)

func _finish() -> void:
	print("GRIDMAP_REGISTRY_RESULT failures=", failures)
	get_tree().quit(int(failures > 0))

func _actor(script: Script) -> Node:
	var actor := Node.new()
	actor.set_script(script)
	add_child(actor)
	return actor

func _pointer(window: Window, point: Vector2, button: InputEventMouse) -> void:
	button.device = 512
	button.window_id = window.get_window_id()
	button.position = window.get_final_transform() * point
	button.global_position = button.position
	Input.parse_input_event(button)
	Input.flush_buffered_events()

func _click(control: Control) -> void:
	var window := control.get_window()
	var center := control.get_global_rect().get_center()
	_pointer(window, center, InputEventMouseMotion.new())
	await _frames(1)
	for pressed in [true, false]:
		var button := InputEventMouseButton.new()
		button.button_index = MOUSE_BUTTON_LEFT
		button.button_mask = MOUSE_BUTTON_MASK_LEFT if pressed else 0
		button.pressed = pressed
		_pointer(window, center, button)
		await _frames(2)

func _key(window: Window, code: Key) -> void:
	for pressed in [true, false]:
		var key := InputEventKey.new()
		key.window_id = window.get_window_id()
		key.keycode = code
		key.physical_keycode = code
		key.pressed = pressed
		Input.parse_input_event(key)
		Input.flush_buffered_events()
		await _frames(1)

func _grid(root: Node) -> GridMap:
	var grid := GridMap.new()
	grid.name = "FixtureGrid"
	root.add_child(grid)
	grid.owner = root
	var library := MeshLibrary.new()
	for entry in [[0, Color.RED], [7, Color.BLUE]]:
		var mesh := BoxMesh.new()
		var material := StandardMaterial3D.new()
		material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		material.albedo_color = entry[1]
		mesh.material = material
		library.create_item(entry[0])
		library.set_item_mesh(entry[0], mesh)
	grid.mesh_library = library
	for index in 4:
		grid.set_cell_item(Vector3i(index, 0, 0), [0, 0, 7, 0][index], [5, 6, 4, 11][index])
	return grid

func _cells(grid: GridMap) -> Array:
	var result := []
	for index in 4:
		var point := Vector3i(index, 0, 0)
		result.append([grid.get_cell_item(point), grid.get_cell_item_orientation(point)])
	return result

func _render_probe(grid: GridMap) -> SubViewport:
	var viewport := SubViewport.new()
	viewport.size = Vector2i(192, 96)
	viewport.world_3d = grid.get_world_3d()
	viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	add_child(viewport)
	var camera := Camera3D.new()
	camera.projection = Camera3D.PROJECTION_ORTHOGONAL
	camera.size = 6
	viewport.add_child(camera)
	camera.position = Vector3(4, 10, 1)
	camera.look_at(Vector3(4, 0, 1), Vector3.FORWARD)
	camera.make_current()
	return viewport

func _pixels(viewport: SubViewport, tag: String) -> Vector2i:
	await _frames(5)
	RenderingServer.force_draw(false)
	var image := viewport.get_texture().get_image()
	if image == null:
		return Vector2i.ZERO
	var counts := Vector2i.ZERO
	for y in image.get_height():
		for x in image.get_width():
			var pixel := image.get_pixel(x, y)
			counts.x += int(pixel.r > 0.8 and pixel.g < 0.15 and pixel.b < 0.15)
			counts.y += int(pixel.b > 0.8 and pixel.g < 0.15 and pixel.r < 0.15)
	var directory := OS.get_environment("GODOT_KOTLIN_SHOT_DIR")
	_check(image.save_png(directory.path_join(tag + ".png")) == OK, "could not archive GridMap pixels")
	return counts

func _run() -> void:
	var editor := get_editor_interface()
	var fs := editor.get_resource_filesystem()
	await _frames(15)
	for frame in 1500:
		if not fs.is_scanning() and editor.get_edited_scene_root() != null:
			break
		await get_tree().process_frame
	var scene := editor.get_edited_scene_root()
	var script := load(CALLBACK) as Script
	var native_plugins := editor.get_base_control().get_parent().get_children().filter(
		func(child): return child.get_class() == "GridMapEditorPlugin")
	_check(scene != null and script != null and native_plugins.size() == 1, "fixture scene or native GridMap plugin missing")
	if failures != 0:
		_finish()
		return
	var plugin: GridMapEditorPlugin = native_plugins[0]
	var actor := _actor(script)
	if OS.get_environment("GODOT_KOTLIN_GRIDMAP_OFFICIAL") == "1":
		var absent := not plugin.has_method("add_cell_replacement") and not plugin.has_method("remove_cell_replacement")
		_check(absent and not actor.call("register_replacement", MAIN_ID, MENU_LABEL),
			"official editor should refuse registration safely")
		print("GRIDMAP_REGISTRY_OFFICIAL api_absent=", absent, " calls=", actor.call("replacement_calls"))
		actor.free()
		_finish()
		return

	var grid := _grid(scene)
	editor.set_main_screen_editor("3D")
	editor.get_selection().clear()
	editor.get_selection().add_node(grid)
	editor.edit_node(grid)
	for frame in 300:
		if plugin.get_current_grid_map() == grid:
			break
		await get_tree().process_frame
	_check(plugin.get_current_grid_map() == grid and RenderingServer.get_rendering_device() != null,
		"the native GridMap plugin and Metal device must be active")
	var registered: bool = actor.call("register_replacement", MAIN_ID, MENU_LABEL)
	var duplicate: bool = not plugin.call("add_cell_replacement", MAIN_ID, "Duplicate", Callable(self, "_finish"))
	var blank: bool = not plugin.call("add_cell_replacement", &"bad", " ", Callable(self, "_finish"))
	var expired := _actor(script)
	var registered_stale: bool = expired.call("register_replacement", STALE_ID, "Expired callback")
	expired.free()
	var menu := editor.get_base_control().find_child("GridMapCellReplacements", true, false) as MenuButton
	_check(registered and duplicate and blank and registered_stale and menu != null,
		"menu registration, duplicate rejection or expiration setup failed")
	if menu == null or not registered:
		_finish()
		return
	_check(menu.is_visible_in_tree() and menu.disabled, "menu should be visible but disabled without a selection")
	await _frames(10)
	var viewport := _render_probe(grid)
	var before := await _pixels(viewport, "before")
	var original := _cells(grid)
	plugin.set_selection(Vector3i.ZERO, Vector3i(2, 0, 0))
	_check(not menu.disabled, "active selection should enable replacement actions")
	var events := [0, 0, 0]
	menu.button_down.connect(func(): events[0] += 1)
	menu.pressed.connect(func(): events[1] += 1)
	menu.about_to_popup.connect(func(): events[2] += 1)
	var popup := menu.get_popup()
	await _click(menu)
	await _frames(5)
	var initially_visible := popup.visible
	plugin.clear_selection()
	await _frames(3)
	var selection_closed := initially_visible and not popup.visible and menu.disabled
	_check(selection_closed, "losing the selection should close and disable the native popup")
	plugin.set_selection(Vector3i.ZERO, Vector3i(2, 0, 0))
	await _click(menu)
	await _frames(5)
	var offered := (popup.visible and not popup.is_embedded() and not popup.has_focus()
		and popup.item_count == 1 and popup.get_item_text(0) == MENU_LABEL)
	var labels := []
	for index in popup.item_count:
		labels.append(popup.get_item_text(index))
	print("GRIDMAP_REGISTRY_POPUP visible=", popup.visible, " embedded=", popup.is_embedded(),
		" focus=", popup.has_focus(), " items=", labels, " menu_rect=", menu.get_global_rect(),
		" hovered=", menu.get_window().gui_get_hovered_control(), " events=", events, " disabled=", menu.disabled,
		" current=", plugin.get_current_grid_map() == grid, " selection=", plugin.has_selection())
	_check(offered, "the native popup must only offer the live action")
	if offered:
		var popup_image := popup.get_texture().get_image()
		_check(popup_image != null and popup_image.save_png(
			OS.get_environment("GODOT_KOTLIN_SHOT_DIR").path_join("replacement-menu.png")) == OK, "could not record native menu")
		await _key(popup, KEY_DOWN)
		await _key(popup, KEY_ENTER)
	var after := await _pixels(viewport, "after")
	var replaced: bool = (_cells(grid) == [[7, 3], [7, 3], [7, 4], [0, 11]]
		and actor.call("replacement_calls") == 1 and actor.call("replacement_written") == 2)
	var manager := editor.get_editor_undo_redo()
	var history := manager.get_history_undo_redo(manager.get_object_history_id(grid))
	var named := history != null and history.get_current_action_name() == "Kotlin palette replacement"
	var undo := named and history.undo() and _cells(grid) == original
	var restored_pixels := await _pixels(viewport, "undo")
	var redo := undo and history.redo() and _cells(grid) == [[7, 3], [7, 3], [7, 4], [0, 11]]
	var redone_pixels := await _pixels(viewport, "redo")
	var rendered := before.x > before.y and after.y > after.x and restored_pixels == before and redone_pixels == after
	var removed: bool = actor.call("unregister_replacement")
	var stale_pruned: bool = not plugin.call("remove_cell_replacement", STALE_ID)
	var closed_after_remove := not menu.visible and not popup.visible
	var last_actor := _actor(script)
	var last_registered: bool = last_actor.call("register_replacement", STALE_ID, "Last callback")
	last_actor.free()
	await _frames(3)
	await _click(menu)
	await _frames(5)
	var closed_after_expiry := last_registered and not menu.visible and not popup.visible
	var cleaned := removed and stale_pruned and closed_after_remove and closed_after_expiry
	print("GRIDMAP_REGISTRY_LIFETIME selection_closed=", selection_closed, " last_expired=", closed_after_expiry)
	print("GRIDMAP_REGISTRY_NATIVE offered=", offered, " replaced=", replaced,
		" undo=", undo, " redo=", redo, " cleaned=", cleaned)
	print("GRIDMAP_REGISTRY_METAL rendered=", rendered, " before=", before, " after=", after)
	_check(offered and replaced and undo and redo and rendered and cleaned, "replacement, undo/redo, render or cleanup failed")
	plugin.clear_selection()
	editor.get_selection().clear()
	editor.edit_node(scene)
	grid.free()
	viewport.free()
	actor.free()
	_finish()
