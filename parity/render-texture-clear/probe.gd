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

func _run() -> void:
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
	relay.call("set_albedo", material, decal, second)
	var replaced := material.albedo_texture == second and decal.texture_albedo == second

	var bounds := true
	if relay.has_method("reject_overwide"):
		var refused: bool = relay.call("reject_overwide", material, decal)
		var intact := material.albedo_texture == second and decal.texture_albedo == second
		bounds = refused and intact
		print("RENDER_TEXTURE_CLEAR_NATIVE refused=", refused, " intact=", intact)
	first = null
	relay.call("set_albedo", material, decal, null)
	var cleared := material.get_texture(BaseMaterial3D.TEXTURE_ALBEDO) == null and material.albedo_texture == null \
		and decal.get_texture(Decal.TEXTURE_ALBEDO) == null and decal.texture_albedo == null
	var sibling := material.normal_texture == peer and decal.texture_normal == peer and material.normal_enabled
	var frame := decal.get_aabb()
	var volume := frame.position == Vector3(-1.5, -1.0, -2.0) and frame.size == Vector3(3.0, 2.0, 4.0)
	var signaled: bool = tracked[0] == 3
	var saved := _roundtrip_material(material) and _roundtrip_decal(decal)
	second = null
	if relay.has_method("settle_managed_references"):
		relay.call("settle_managed_references")
	var released := false
	for _frame in range(8):
		await process_frame
		released = not is_instance_id_valid(ids[0]) and not is_instance_id_valid(ids[1])
		if released:
			break
	var failures := 0 if assigned and replaced and cleared and sibling and volume and signaled and saved and released and bounds else 1
	print("RENDER_TEXTURE_CLEAR assigned=", assigned, " replaced=", replaced, " cleared=", cleared,
		" sibling=", sibling, " volume=", volume, " signaled=", signaled, " saved=", saved, " released=", released)
	print("RENDER_TEXTURE_CLEAR_RESULT failures=", failures)
	quit(failures)

func _roundtrip_material(material: StandardMaterial3D) -> bool:
	for extension in ["tres", "res"]:
		var path := "user://render-texture-clear.%s" % extension
		if ResourceSaver.save(material, path) != OK:
			return false
		var copy := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) as StandardMaterial3D
		DirAccess.remove_absolute(path)
		if copy == null or copy.albedo_texture != null or copy.normal_texture == null or not copy.normal_enabled:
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
		copy.free()
		if not restored:
			return false
	return true
