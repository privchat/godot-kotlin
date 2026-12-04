extends SceneTree

const SOURCE := "res://scripts/kotlin_native_resource_maps.kt"
const ROWS := [
	[&"boxes", TYPE_STRING_NAME, &"StyleBox", &"normal", &"hover", &"pressed"],
	[&"shapes", TYPE_NODE_PATH, &"Shape2D", ^"主/Shape", ^"副/Shape", ^"空/Shape"],
	[&"scenes", TYPE_STRING_NAME, &"PackedScene", &"剧情🎮", &"备用", null],
	[&"tiles", TYPE_NODE_PATH, &"TileSet", ^"地形", ^"后景", null],
	[&"textures", TYPE_STRING, &"Texture2D", "章节 🎮", "别名", "clear"],
]


func _initialize() -> void:
	_probe.call_deferred()


func _typed(row: Array, entries: Dictionary = {}, value_class: StringName = &"") -> Dictionary:
	return Dictionary(entries, row[1], "", null, TYPE_OBJECT, row[2] if value_class == &"" else value_class, null)


func _matches(value: Variant, row: Array, expected: Dictionary) -> bool:
	if not value is Dictionary or value.get_typed_key_builtin() != row[1] \
			or value.get_typed_value_builtin() != TYPE_OBJECT or value.get_typed_value_class_name() != row[2] \
			or value.get_typed_key_class_name() != &"" or value.get_typed_value_script() != null \
			or value.size() != expected.size():
		return false
	for key in expected:
		if not value.has(key) or (typeof(value[key]) != TYPE_OBJECT and value[key] != null):
			return false
		var id: int = 0 if value[key] == null else value[key].get_instance_id()
		if id != expected[key]:
			return false
	return true


func _resource(index: int, generation: int) -> Resource:
	match index:
		0:
			var box := StyleBoxFlat.new()
			box.content_margin_left = 7.0 * generation
			box.content_margin_right = 11.0 * generation
			return box
		1:
			var shape := CircleShape2D.new()
			shape.radius = 10.0 * generation
			return shape
		2:
			var base := Node2D.new()
			base.name = "剧情"
			var child := Node2D.new()
			child.name = "Marker"
			child.position = Vector2(3, 5) * generation
			base.add_child(child)
			child.owner = base
			var packed := PackedScene.new()
			var packed_ok := packed.pack(base) == OK
			base.free()
			return packed if packed_ok else null
		3:
			var image := Image.create_empty(16, 16, false, Image.FORMAT_RGBA8)
			image.fill(Color.CORNFLOWER_BLUE if generation == 1 else Color.CORAL)
			var atlas := TileSetAtlasSource.new()
			atlas.texture = ImageTexture.create_from_image(image)
			atlas.create_tile(Vector2i.ZERO)
			var tiles := TileSet.new()
			tiles.add_source(atlas, 7)
			return tiles
		4:
			var texture := GradientTexture2D.new()
			texture.width = 12 * generation
			texture.height = 8
			texture.gradient = Gradient.new()
			return texture
	return null


func _expected(row: Array, value: Resource) -> Dictionary:
	var id := value.get_instance_id()
	var entries := {row[3]: id, row[4]: id}
	if row[5] != null:
		entries[row[5]] = 0
	return entries


func _seed(config: Resource, generation: int, use_setter: bool) -> Dictionary:
	var methods := true
	var detached := true
	var refs: Array[WeakRef] = []
	for index in ROWS.size():
		var row: Array = ROWS[index]
		var asset := _resource(index, generation)
		if asset == null:
			return {}
		asset.resource_name = "Sample-%d" % generation
		refs.append(weakref(asset))
		var entries := {row[3]: asset, row[4]: asset}
		if row[5] != null:
			entries[row[5]] = null
		var input := _typed(row, entries)
		var expected := _expected(row, asset)
		var field: StringName = row[0]
		methods = _matches(config.call("echo_" + str(field), input), row, expected) \
			and _matches(config.call("echo_" + str(field), _typed(row)), row, {}) and methods
		if use_setter:
			config.set(field, input)
		else:
			config.call("replace_" + str(field), input)
		input.clear()
		var view: Dictionary = config.get(field)
		view.clear()
		detached = _matches(config.get(field), row, expected) and detached
	return {"methods": methods, "detached": detached, "refs": refs}


func _body(scene: Node2D, label: String, x: float) -> StaticBody2D:
	var body := StaticBody2D.new()
	body.name = label
	body.position.x = x
	var slot := CollisionShape2D.new()
	slot.name = "Shape"
	body.add_child(slot)
	scene.add_child(body)
	return body


func _apply(config: Resource, generation: int) -> bool:
	var scene := Node2D.new()
	root.add_child(scene)
	var theme := Theme.new()
	theme.set_stylebox(&"pressed", &"Button", StyleBoxEmpty.new())
	var applied_theme: bool = config.call("apply_theme", theme) == true
	var box := theme.get_stylebox(&"normal", &"Button")
	var skinned := applied_theme and not theme.has_stylebox(&"pressed", &"Button") \
		and box == theme.get_stylebox(&"hover", &"Button") and box.get_minimum_size().x == 18.0 * generation
	var main_body := _body(scene, "主", 0.0)
	var alias_body := _body(scene, "副", 200.0)
	var empty_body := _body(scene, "空", 400.0)
	empty_body.get_node(^"Shape").shape = RectangleShape2D.new()
	var shaped: bool = config.call("apply_shapes", scene) == true
	var main_slot := main_body.get_node(^"Shape") as CollisionShape2D
	var alias_slot := alias_body.get_node(^"Shape") as CollisionShape2D
	var empty_slot := empty_body.get_node(^"Shape") as CollisionShape2D
	shaped = shaped and main_slot.shape == alias_slot.shape and main_slot.shape is CircleShape2D \
		and main_slot.shape.radius == 10.0 * generation and empty_slot.shape == null
	var parent := Node2D.new()
	scene.add_child(parent)
	var spawned: bool = config.call("spawn_scene", parent, &"剧情🎮") == true \
		and config.call("spawn_scene", parent, &"absent") == false and parent.get_child_count() == 1
	var placed := parent.get_child(0) as Node2D if spawned else null
	var placed_marker := placed.get_node_or_null(^"Marker") as Node2D if placed != null else null
	spawned = spawned and placed_marker != null and placed_marker.position == Vector2(3, 5) * generation
	var terrain := TileMapLayer.new()
	terrain.name = "地形"
	var backdrop := TileMapLayer.new()
	backdrop.name = "后景"
	scene.add_child(terrain)
	scene.add_child(backdrop)
	var tiled: bool = config.call("apply_tiles", scene) == true and terrain.tile_set != null \
		and terrain.tile_set == backdrop.tile_set and terrain.get_cell_source_id(Vector2i(2, 3)) == 7 \
		and backdrop.get_cell_atlas_coords(Vector2i(2, 3)) == Vector2i.ZERO
	var sprite := Sprite2D.new()
	scene.add_child(sprite)
	var textured: bool = config.call("apply_texture", sprite, "章节 🎮") == true
	var chosen := sprite.texture
	textured = textured and chosen != null and chosen.get_width() == 12 * generation \
		and sprite.get_rect().size == Vector2(12 * generation, 8) \
		and config.call("apply_texture", sprite, "别名") == true and sprite.texture == chosen \
		and config.call("apply_texture", sprite, "missing") == false and sprite.texture == chosen \
		and config.call("apply_texture", sprite, "clear") == true and sprite.texture == null
	await physics_frame
	await physics_frame
	var query := PhysicsPointQueryParameters2D.new()
	query.position = Vector2(1, 1)
	var direct := scene.get_world_2d().direct_space_state
	var hits := direct.intersect_point(query)
	var collision: bool = hits.size() == 1 and hits[0].collider_id == main_body.get_instance_id()
	hits.clear()
	query.position = Vector2(401, 1)
	collision = collision and direct.intersect_point(query).is_empty()
	var ids := [scene.get_instance_id(), parent.get_instance_id(), placed.get_instance_id() if placed else 0]
	scene.free()
	print("NATIVE_RESOURCE_MAPS_APPLICATION theme=", skinned, " shape=", shaped, " physics=", collision,
		" scene=", spawned, " tiles=", tiled, " textures=", textured)
	return skinned and shaped and collision and spawned and tiled and textured \
		and ids.all(func(id: int): return id != 0 and not is_instance_id_valid(id))


func _roundtrip(config: Resource, extension: String, generation: int) -> bool:
	var path := "res://native-resource-maps-%d.%s" % [OS.get_process_id(), extension]
	if ResourceSaver.save(config, path) != OK:
		return false
	var restored := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var removed := DirAccess.remove_absolute(path) == OK
	if restored == null or not removed:
		return false
	for row in ROWS:
		var values: Variant = restored.get(row[0])
		if not values is Dictionary:
			return false
		var asset: Variant = values.get(row[3])
		if generation == 0:
			if not _matches(values, row, {}):
				return false
		elif not asset is Resource or asset.resource_name != "Sample-%d" % generation \
				or not _matches(values, row, _expected(row, asset)):
			return false
	if generation == 0:
		return true
	return await _apply(restored, generation)


func _rejects_call(config: Resource, method: String, input: Variant) -> bool:
	var expression := Expression.new()
	if expression.parse(method + "(value)", ["value"]) != OK:
		return false
	expression.execute([input], config, false)
	return expression.has_execute_failed()


func _reject_inputs(config: Resource) -> bool:
	var refused := 0
	var refused_properties := 0
	for row in ROWS:
		var values: Dictionary = config.get(row[0])
		var asset: Resource = values[row[3]]
		var expected := _expected(row, asset)
		var wrong_key_type := TYPE_NODE_PATH if row[1] == TYPE_STRING_NAME else TYPE_STRING_NAME
		var invalid := [
			{row[3]: asset, row[4]: Resource.new()}, _typed(row, {}, &"Resource"),
			Dictionary({}, wrong_key_type, "", null, TYPE_OBJECT, row[2], null),
			{StringName(row[3]) if row[1] == TYPE_STRING else str(row[3]): asset},
		]
		if row[5] == null:
			invalid.append({row[3]: asset, row[4]: null})
		if row[0] == &"textures":
			var longest := "界".repeat(256)
			var accepted: Variant = config.call("echo_textures", {longest: asset})
			if not _matches(accepted, row, {longest: asset.get_instance_id()}):
				return false
			var oversized: Dictionary = {}
			for index in 257:
				oversized[str(index)] = asset
			invalid.append({row[3]: asset, longest + "界": asset})
			invalid.append(oversized)
			var bounded := oversized.duplicate()
			bounded.erase("256")
			var bounded_ids := {}
			for key in bounded:
				bounded_ids[key] = asset.get_instance_id()
			if not _matches(config.call("echo_textures", bounded), row, bounded_ids):
				return false
		for index in invalid.size():
			var bad: Variant = invalid[index]
			# Existing String resource exports accept the legacy wider domain.
			if row[0] != &"textures" or index == 0:
				config.set(row[0], bad)
				if not _matches(config.get(row[0]), row, expected):
					return false
				refused_properties += 1
			if not _rejects_call(config, "replace_" + str(row[0]), bad) \
					or not _matches(config.get(row[0]), row, expected):
				return false
			refused += 1
		if row[0] == &"textures":
			config.set(row[0], {^"wrong-key": asset})
			if not _matches(config.get(row[0]), row, expected):
				return false
			refused_properties += 1
		var derived := _typed(row, {row[3]: asset}, asset.get_class())
		var untyped := {row[3]: asset}
		for input in [derived, untyped]:
			if not _matches(config.call("echo_" + str(row[0]), input), row, {row[3]: asset.get_instance_id()}):
				return false
	print("NATIVE_RESOURCE_MAPS_REFUSALS properties=", refused_properties, " methods=", refused)
	return refused_properties == 20 and refused == 24 and _legacy_resource_map(config)


func _legacy_resource_map(config: Resource) -> bool:
	var asset := GradientTexture2D.new()
	var longest := "界".repeat(257)
	var legacy: Dictionary = {StringName("old-name"): asset, longest: asset}
	for index in 257:
		legacy[str(index)] = asset
	var output: Variant = config.call("echo_required_textures", legacy)
	var preserved: bool = output is Dictionary and not output.is_typed() and output.size() == legacy.size() \
		and output["old-name"] == asset and output[longest] == asset and output["256"] == asset \
		and output.keys().all(func(key: Variant): return typeof(key) == TYPE_STRING)
	var rejects_nil := _rejects_call(config, "echo_required_textures", {"bad": null})
	print("NATIVE_RESOURCE_MAPS_LEGACY long_key=", preserved, " count=", legacy.size(),
		" string_name_conversion=", preserved, " nil_refused=", rejects_nil)
	legacy["old-null"] = null
	config.set(&"textures", legacy)
	var stored: Dictionary = config.get(&"textures")
	var property_preserved: bool = stored.size() == 260 and stored.get_typed_key_builtin() == TYPE_STRING \
		and stored.get_typed_value_class_name() == &"Texture2D" and stored[longest] == asset \
		and stored["old-name"] == asset and stored.has("old-null") and stored["old-null"] == null
	print("NATIVE_RESOURCE_MAPS_LEGACY_PROPERTY size=", stored.size(), " preserved=", property_preserved)
	return preserved and rejects_nil and property_preserved



func _collect_wrappers() -> void:
	var path := "res://scripts/BuildProfileLifetime.cs"
	if ResourceLoader.exists(path):
		var helper := Node.new()
		helper.set_script(load(path))
		for _frame in 3:
			helper.call("CollectWrappers")
			await process_frame
		helper.free()
	await process_frame


func _all_alive(refs: Array) -> bool:
	return refs.all(func(ref: WeakRef): return ref.get_ref() != null)


func _all_freed(refs: Array) -> bool:
	return refs.all(func(ref: WeakRef): return ref.get_ref() == null)


func _probe() -> void:
	var script := load(SOURCE) as Script
	var config := script.new() as Resource if script and script.can_instantiate() else null
	if config == null:
		print("NATIVE_RESOURCE_MAPS_RESULT failures=1")
		quit(1)
		return
	var defaults := true
	for row in ROWS:
		defaults = _matches(config.get(row[0]), row, {}) and defaults
	var first := _seed(config, 1, false)
	if first.is_empty():
		print("NATIVE_RESOURCE_MAPS_RESULT failures=1")
		quit(1)
		return
	await _collect_wrappers()
	var retained := _all_alive(first.refs)
	var applied := await _apply(config, 1)
	var second := _seed(config, 2, true)
	await _collect_wrappers()
	var released := _all_freed(first.refs) and _all_alive(second.refs)
	applied = (await _apply(config, 2)) and applied
	var text := await _roundtrip(config, "tres", 2)
	var binary := await _roundtrip(config, "res", 2)
	var strict := true
	if not OS.get_cmdline_user_args().has("--shared"):
		strict = _reject_inputs(config)
		print("NATIVE_RESOURCE_MAPS_KOTLIN malformed_atomic=", strict)
	for row in ROWS:
		config.set(row[0], _typed(row))
	await _collect_wrappers()
	released = _all_freed(second.refs) and released
	var cleared := await _roundtrip(config, "res", 0)
	var third := _seed(config, 3, false)
	await _collect_wrappers()
	retained = _all_alive(third.refs) and retained
	third.refs.append(weakref(config))
	config = null
	await _collect_wrappers()
	var cleanup := _all_freed(third.refs)
	var methods: bool = first.methods and second.methods and third.methods
	var detached: bool = first.detached and second.detached and third.detached
	var passed: bool = defaults and methods and detached and retained and applied and released \
		and text and binary and strict and cleared and cleanup
	print("NATIVE_RESOURCE_MAPS_SHARED defaults=", defaults, " methods=", methods, " detached=", detached,
		" retained=", retained, " applied=", applied, " released=", released, " text=", text, " binary=", binary,
		" cleared=", cleared, " cleanup=", cleanup)
	print("NATIVE_RESOURCE_MAPS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
