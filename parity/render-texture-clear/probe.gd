extends SceneTree

class LocalRelay:
	extends Node

	func set_albedo(material: BaseMaterial3D, decal: Decal, texture: Texture2D) -> void:
		material.set_texture(BaseMaterial3D.TEXTURE_ALBEDO, texture)
		decal.set_texture(Decal.TEXTURE_ALBEDO, texture)

func _initialize() -> void:
	call_deferred("_run")

func _texture(size: Vector2i, fill: Color) -> ImageTexture:
	var pixels := Image.create_empty(size.x, size.y, false, Image.FORMAT_RGBA8)
	pixels.fill(fill)
	return ImageTexture.create_from_image(pixels)

func _configure_peer(material: BaseMaterial3D, decal: Decal, peer: Texture2D) -> void:
	material.normal_enabled = true
	material.set_texture(BaseMaterial3D.TEXTURE_NORMAL, peer)
	decal.set_texture(Decal.TEXTURE_NORMAL, peer)

func _place_plane(viewport: SubViewport, material: Material, x: float, layer: int) -> void:
	var plane := PlaneMesh.new()
	plane.size = Vector2(2.0, 2.0)
	var mesh := MeshInstance3D.new()
	mesh.mesh = plane
	mesh.material_override = material
	mesh.layers = layer
	mesh.position.x = x
	viewport.add_child(mesh)

func _mount_render_scene(material: StandardMaterial3D, decal: Decal) -> SubViewport:
	var container := SubViewportContainer.new()
	var viewport := SubViewport.new()
	viewport.size = Vector2i(150, 64)
	viewport.transparent_bg = true
	viewport.own_world_3d = true
	viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(container)
	container.add_child(viewport)

	material.specular_mode = BaseMaterial3D.SPECULAR_DISABLED
	material.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
	_place_plane(viewport, material, -2.5, 1)

	var receiver := StandardMaterial3D.new()
	receiver.albedo_color = Color.GREEN
	receiver.roughness = 1.0
	_place_plane(viewport, receiver, 0.0, 2)

	decal.cull_mask = 2
	decal.position.y = 0.45
	viewport.add_child(decal)

	var emission_receiver := StandardMaterial3D.new()
	emission_receiver.albedo_color = Color.BLACK
	emission_receiver.roughness = 1.0
	_place_plane(viewport, emission_receiver, 2.5, 4)

	var emission := Decal.new()
	emission.cull_mask = 4
	emission.size = Vector3(1.5, 2.0, 1.5)
	emission.position = Vector3(2.5, 0.45, 0.0)
	emission.texture_emission = _texture(Vector2i(2, 2), Color.MAGENTA)
	viewport.add_child(emission)

	var light := DirectionalLight3D.new()
	light.rotation_degrees.x = -90.0
	light.light_energy = 2.0
	viewport.add_child(light)

	var camera := Camera3D.new()
	camera.projection = Camera3D.PROJECTION_ORTHOGONAL
	camera.size = 7.5
	camera.keep_aspect = Camera3D.KEEP_WIDTH
	camera.position.y = 6.0
	camera.rotation_degrees.x = -90.0
	viewport.add_child(camera)
	camera.make_current()
	return viewport

func _strongest_channel(color: Color) -> String:
	if minf(color.r, minf(color.g, color.b)) > 0.85:
		return "white"
	if minf(color.r, color.b) > color.g + 0.2:
		return "magenta"
	if color.r > maxf(color.g, color.b) + 0.2:
		return "red"
	if color.g > maxf(color.r, color.b) + 0.2:
		return "green"
	if color.b > maxf(color.r, color.g) + 0.2:
		return "blue"
	return "unknown"

func _verify_frame(viewport: SubViewport, step: String, expected_plane: String, expected_decal: String) -> bool:
	for _frame in range(3):
		await process_frame
	RenderingServer.force_draw(false)
	var image := viewport.get_texture().get_image()
	if image == null or image.get_size() != viewport.size:
		return false
	image.convert(Image.FORMAT_RGBA8)
	var plane_pixel := image.get_pixel(25, 32)
	var decal_pixel := image.get_pixel(75, 32)
	var emission_pixel := image.get_pixel(125, 32)
	var sampled := true
	for y in range(30, 35):
		for offset in range(-2, 3):
			sampled = sampled and _strongest_channel(image.get_pixel(25 + offset, y)) == expected_plane
			sampled = sampled and _strongest_channel(image.get_pixel(75 + offset, y)) == expected_decal
			sampled = sampled and _strongest_channel(image.get_pixel(125 + offset, y)) == "magenta"
	var directory := OS.get_environment("GODOT_KOTLIN_SHOT_DIR")
	var saved := not directory.is_empty() and image.save_png(directory.path_join(step + ".png")) == OK
	var digest := HashingContext.new()
	digest.start(HashingContext.HASH_SHA256)
	digest.update(image.get_data())
	print("RENDER_TEXTURE_CLEAR_GPU step=", step, " material=", _strongest_channel(plane_pixel),
		" decal=", _strongest_channel(decal_pixel), " emission=", _strongest_channel(emission_pixel), " matches=", sampled,
		" sha256=", digest.finish().hex_encode())
	return sampled and saved

func _run() -> void:
	var gpu := "--require-rendering-device" in OS.get_cmdline_user_args()
	if gpu and RenderingServer.get_rendering_device() == null:
		print("RENDER_TEXTURE_CLEAR_GPU_MISSING RenderingDevice")
		quit(1)
		return
	var relay: Node
	if "--stock" in OS.get_cmdline_user_args():
		relay = LocalRelay.new()
	else:
		var script := load("res://scripts/kotlin_render_texture_clear.kt")
		if script == null or not script.can_instantiate():
			quit(1)
			return
		relay = script.new()
	root.add_child(relay)
	var material := StandardMaterial3D.new()
	var decal := Decal.new()
	decal.size = Vector3(3.0, 2.0, 4.0)
	var viewport: SubViewport
	if gpu:
		viewport = _mount_render_scene(material, decal)
	else:
		root.add_child(decal)

	var peer := _texture(Vector2i(2, 4), Color(0.5, 0.5, 1.0, 1.0))
	_configure_peer(material, decal, peer)
	var tracked := [0]
	material.property_list_changed.connect(func() -> void: tracked[0] += 1)
	var first := _texture(Vector2i(3, 2), Color.RED)
	var second := _texture(Vector2i(4, 3), Color.BLUE)
	var ids := [first.get_instance_id(), second.get_instance_id()]
	relay.call("set_albedo", material, decal, first)
	var assigned := material.get_texture(BaseMaterial3D.TEXTURE_ALBEDO) == first and material.albedo_texture == first \
		and decal.get_texture(Decal.TEXTURE_ALBEDO) == first and decal.texture_albedo == first
	var visually_assigned := viewport == null or await _verify_frame(viewport, "assigned", "red", "red")
	relay.call("set_albedo", material, decal, second)
	var replaced := material.albedo_texture == second and decal.texture_albedo == second

	var bounds := true
	if relay.has_method("reject_overwide"):
		var refused: bool = relay.call("reject_overwide", material, decal)
		var intact := material.albedo_texture == second and decal.texture_albedo == second
		bounds = refused and intact
		print("RENDER_TEXTURE_CLEAR_NATIVE refused=", refused, " intact=", intact)
	var visually_replaced := viewport == null or await _verify_frame(viewport, "replaced", "blue", "blue")
	first = null
	relay.call("set_albedo", material, decal, null)
	var cleared := material.get_texture(BaseMaterial3D.TEXTURE_ALBEDO) == null and material.albedo_texture == null \
		and decal.get_texture(Decal.TEXTURE_ALBEDO) == null and decal.texture_albedo == null
	var visually_cleared := viewport == null or await _verify_frame(viewport, "cleared", "white", "green")
	var sibling := material.normal_texture == peer and decal.texture_normal == peer and material.normal_enabled
	var frame := decal.get_aabb()
	var volume := frame.position == Vector3(-1.5, -1.0, -2.0) and frame.size == Vector3(3.0, 2.0, 4.0)
	var signaled: bool = tracked[0] == 3
	var saved_material := _roundtrip_material(material)
	var saved_decal := _roundtrip_decal(decal)
	if not saved_material or not saved_decal:
		print("RENDER_TEXTURE_CLEAR_ROUNDTRIP material=", saved_material, " decal=", saved_decal)
	var saved := saved_material and saved_decal
	second = null
	if relay.has_method("settle_managed_references"):
		relay.call("settle_managed_references")
	var released := false
	for _frame in range(8):
		await process_frame
		released = not is_instance_id_valid(ids[0]) and not is_instance_id_valid(ids[1])
		if released:
			break
	var rendered := visually_assigned and visually_replaced and visually_cleared
	var failures := 0 if rendered and assigned and replaced and cleared and sibling and volume and signaled and saved and released and bounds else 1
	print("RENDER_TEXTURE_CLEAR assigned=", assigned, " replaced=", replaced, " cleared=", cleared,
		" sibling=", sibling, " volume=", volume, " signaled=", signaled, " saved=", saved, " released=", released)
	print("RENDER_TEXTURE_CLEAR_RESULT failures=", failures)
	if gpu:
		viewport.get_parent().free()
	else:
		decal.free()
	relay.free()
	quit(failures)

func _roundtrip_material(material: StandardMaterial3D) -> bool:
	for extension in ["tres", "res"]:
		var path := "user://render-texture-clear.%s" % extension
		if ResourceSaver.save(material, path) != OK:
			return false
		var copy := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) as StandardMaterial3D
		DirAccess.remove_absolute(path)
		if copy == null or copy.albedo_texture != null or copy.normal_texture == null or not copy.normal_enabled:
			if copy != null:
				print("RENDER_TEXTURE_CLEAR_MATERIAL_STATE albedo=", copy.albedo_texture != null,
					" normal=", copy.normal_texture != null, " enabled=", copy.normal_enabled)
			return false
	return true

func _roundtrip_decal(decal: Decal) -> bool:
	var scene := PackedScene.new()
	if scene.pack(decal) != OK:
		return false
	for extension in ["tscn", "scn"]:
		var path := "user://render-texture-clear.%s" % extension
		if ResourceSaver.save(scene, path) != OK:
			return false
		var packed := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) as PackedScene
		DirAccess.remove_absolute(path)
		if packed == null:
			return false
		var copy := packed.instantiate() as Decal
		if copy == null:
			return false
		var restored := copy.texture_albedo == null and copy.texture_normal != null and copy.size == decal.size
		if not restored:
			print("RENDER_TEXTURE_CLEAR_DECAL_STATE albedo=", copy.texture_albedo != null,
				" normal=", copy.texture_normal != null, " size=", copy.size, " expected_size=", decal.size)
		copy.free()
		if not restored:
			return false
	return true
