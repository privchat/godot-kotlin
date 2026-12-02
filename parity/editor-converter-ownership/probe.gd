@tool
extends "res://convert/base_probe.gd"

const META := "converter_ownership_"

func metadata(field: String, fallback: Variant) -> Variant:
	return Engine.get_meta(StringName(META + field), fallback)

func set_mode(decline: bool) -> void:
	for suffix in ["discard_id", "spare_id", "selected_id"]:
		Engine.remove_meta(StringName(META + suffix))
	Engine.set_meta(&"converter_ownership_decline", decline)

func discarded() -> bool:
	var unused: int = metadata("spare_id", 0)
	var declined: int = metadata("discard_id", 0)
	return unused != 0 and declined != 0 and not is_instance_id_valid(unused) and not is_instance_id_valid(declined)

func activate(node: CollisionShape3D) -> bool:
	var menu: PopupMenu = await _menu(node)
	var item := _conversion_item(menu)
	if item >= 0:
		menu.id_pressed.emit(menu.get_item_id(item))
		await _frames(6)
	if menu != null:
		menu.hide()
	return item >= 0

func _run() -> void:
	await _frames(20)
	var editor := get_editor_interface()
	editor.open_scene_from_path(SCENE)
	for frame in 160:
		var attached := editor.get_edited_scene_root()
		if attached != null and attached.scene_file_path == SCENE and attached.is_inside_tree():
			break
		await get_tree().process_frame
	var root := editor.get_edited_scene_root()
	var node: CollisionShape3D = root.get_node_or_null("Shape") if root != null else null
	if node == null:
		get_tree().quit(1)
		return

	for round_ in 2:
		var box := BoxShape3D.new()
		var width := 6.0 + round_ * 4.0
		box.size = Vector3(width, 1.0, 1.0)
		node.shape = box
		var converter := EditorResourceConversionPlugin.new()
		converter.set_script(load("@SCRIPT@"))
		var weak: WeakRef = weakref(converter)
		add_resource_conversion_plugin(converter)

		set_mode(false)
		var offered := await activate(node)
		var selected_id: int = metadata("selected_id", 0)
		var submitted := (selected_id != 0 and node.shape is SphereShape3D
			and is_equal_approx(node.shape.radius, width / 2.0))
		if submitted:
			print("CONVERTER_NATIVE_REFS round=", round_, " count=", node.shape.get_reference_count())
		# Inspector assigns its scene-local counterpart. The converter's temporary can then die.
		var handoff := selected_id != 0 and not is_instance_id_valid(selected_id)
		var temporary_released := discarded()
		var output := "res://convert/owned_%d.tres" % round_
		var persisted := false
		if submitted and ResourceSaver.save(node.shape, output) == OK:
			var loaded := ResourceLoader.load(output, "SphereShape3D", ResourceLoader.CACHE_MODE_IGNORE) as SphereShape3D
			persisted = loaded != null and is_equal_approx(loaded.radius, width / 2.0)

		node.shape = box
		set_mode(true)
		var decline_offered := await activate(node)
		var preserved: bool = metadata("selected_id", -1) == 0 and node.shape == box and box.size.x == width
		var declined_released := discarded()
		var outside: bool = metadata("outside_refused", false)

		remove_resource_conversion_plugin(converter)
		converter = null
		await _frames(6)
		if weak.get_ref() != null and ResourceLoader.exists(COLLECTOR):
			var collector: RefCounted = load(COLLECTOR).new()
			collector.call("collect_wrappers")
			await _frames(6)
		var unregistered := weak.get_ref() == null
		var off_menu: PopupMenu = await _menu(node)
		var inactive := off_menu != null and _conversion_item(off_menu) < 0
		if off_menu != null:
			off_menu.hide()
		var ok := (offered and submitted and handoff and temporary_released and persisted and decline_offered and preserved
			and declined_released and outside and unregistered and inactive)
		_check(ok, "owned inspector converter round %d" % round_)
		print("CSHARP_EDITOR_CONVERTER_OWNERSHIP_ROUND round=", round_, " submitted=", submitted,
			" handoff=", handoff, " temporary_released=", temporary_released, " persisted=", persisted, " declined=", decline_offered and preserved,
			" declined_released=", declined_released, " outside=", outside, " unregistered=", unregistered, " inactive=", inactive)

	for suffix in ["discard_id", "spare_id", "selected_id", "outside_refused", "decline"]:
		Engine.remove_meta(StringName(META + suffix))
	editor.inspect_object(root)
	await _frames(5)
	print("CSHARP_EDITOR_CONVERTER_OWNERSHIP_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)
