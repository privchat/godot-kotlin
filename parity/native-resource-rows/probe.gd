extends SceneTree

const SOURCE := "res://scripts/kotlin_native_resource_rows.kt"
const ROWS := [
	[&"playlists", TYPE_NODE_PATH, &"AudioStream", ^"Sound", ^"Silent", true],
	[&"textures", TYPE_STRING_NAME, &"Texture2D", &"角色🎮", &"空", false],
	[&"paths", TYPE_NODE_PATH, &"Curve3D", ^"Stages", ^"EmptyStages", false],
	[&"tiles", TYPE_STRING_NAME, &"PackedScene", &"区域🎮", &"空", true],
	[&"labels", TYPE_STRING, &"LabelSettings", "界面 🎮", "empty", true],
]


func _initialize() -> void:
	_run.call_deferred()


func _outer(row: Array, entries: Dictionary = {}, key_type: int = TYPE_NIL) -> Dictionary:
	return Dictionary(entries, row[1] if key_type == TYPE_NIL else key_type, "", null, TYPE_ARRAY, "", null)


func _inner(row: Array, values: Array = [], asset_class: StringName = &"") -> Array:
	return Array(values, TYPE_OBJECT, row[2] if asset_class == &"" else asset_class, null)


func _matches(value: Variant, row: Array, expected: Dictionary) -> bool:
	if not value is Dictionary or value.get_typed_key_builtin() != row[1] \
			or value.get_typed_value_builtin() != TYPE_ARRAY or value.get_typed_value_class_name() != &"" \
			or value.get_typed_value_script() != null or value.size() != expected.size():
		return false
	for key in value:
		if typeof(key) != row[1] or not expected.has(key):
			return false
		var items: Variant = value[key]
		if not items is Array or items.get_typed_builtin() != TYPE_OBJECT or items.get_typed_class_name() != row[2] \
				or items.get_typed_script() != null or items.size() != expected[key].size():
			return false
		for index in items.size():
			var item: Variant = items[index]
			if (0 if item == null else item.get_instance_id()) != expected[key][index]:
				return false
	return true


func _asset(index: int, scale: int) -> Resource:
	match index:
		0:
			var audio := AudioStreamWAV.new()
			audio.format = AudioStreamWAV.FORMAT_8_BITS
			audio.mix_rate = 8000
			var bytes := PackedByteArray()
			bytes.resize(4000 * scale)
			bytes.fill(16 * scale)
			audio.data = bytes
			return audio
		1:
			var texture := GradientTexture2D.new()
			texture.width = 8 * scale
			texture.height = 8
			texture.gradient = Gradient.new()
			return texture
		2:
			var curve := Curve3D.new()
			curve.add_point(Vector3.ZERO)
			curve.add_point(Vector3(8, 0, 0) * scale)
			return curve
		3:
			var marker := Node2D.new()
			marker.name = "TileMarker"
			marker.set_meta(&"row_scale", scale)
			var packed := PackedScene.new()
			var success := packed.pack(marker) == OK
			marker.free()
			return packed if success else null
		4:
			var settings := LabelSettings.new()
			settings.font_size = 16 * scale
			settings.outline_size = scale
			return settings
	return null


func _entries(row: Array, first: Variant, second: Variant, ids: bool) -> Dictionary:
	var values := [first, second, first]
	if row[5]:
		values.insert(1, 0 if ids else null)
	return {row[3]: values, row[4]: []} if ids else _outer(row, {row[3]: _inner(row, values), row[4]: _inner(row)})


func _seed(config: Resource, generation: int, setter: bool) -> Dictionary:
	var methods := true
	var detached := true
	var refs: Array[WeakRef] = []
	for index in ROWS.size():
		var row: Array = ROWS[index]
		var first := _asset(index, generation)
		var second := _asset(index, 2 * generation)
		first.resource_name = "First-%d" % generation
		second.resource_name = "Second-%d" % generation
		refs.append(weakref(first))
		refs.append(weakref(second))
		var input := _entries(row, first, second, false)
		var expected := _entries(row, first.get_instance_id(), second.get_instance_id(), true)
		methods = _matches(config.call("echo_" + str(row[0]), input), row, expected) \
			and _matches(config.call("echo_" + str(row[0]), _outer(row)), row, {}) and methods
		if setter:
			config.set(row[0], input)
		else:
			config.call("replace_" + str(row[0]), input)
		input[row[3]].clear()
		input.clear()
		var output: Dictionary = config.get(row[0])
		output[row[3]].reverse()
		output[row[3]].clear()
		detached = _matches(config.get(row[0]), row, expected) and detached
	return {"methods": methods, "detached": detached, "refs": refs}


func _sound(host: Node, title: String) -> AudioStreamPlayer:
	var player := AudioStreamPlayer.new()
	player.name = title
	host.add_child(player)
	return player


func _apply(config: Resource, generation: int) -> bool:
	var host := Node3D.new()
	root.add_child(host)
	var player := _sound(host, "Sound")
	var silent := _sound(host, "Silent")
	silent.stream = _asset(0, 1)
	silent.play()
	var applied_audio: bool = config.call("apply_playlists", host) == true
	var playlist := player.stream as AudioStreamPlaylist
	var audio_ok: bool = applied_audio and player.playing and silent.stream == null and not silent.playing \
		and playlist != null and playlist.stream_count == 4 and playlist.get_list_stream(1) == null \
		and playlist.get_list_stream(0) == playlist.get_list_stream(3) \
		and is_equal_approx(playlist.get_list_stream(0).get_length(), 0.5 * generation) \
		and is_equal_approx(playlist.get_list_stream(2).get_length(), float(generation)) \
		and is_equal_approx(playlist.get_length(), 2.0 * generation)
	player.stop()
	player.stream = null

	var gltf := GLTFState.new()
	var frames := SpriteFrames.new()
	var profile := &"角色🎮"
	var texture_ok: bool = config.call("apply_textures", gltf, frames, profile) == true
	var image_rows := gltf.get_images()
	var sprite := AnimatedSprite2D.new()
	sprite.sprite_frames = frames
	sprite.animation = profile
	host.add_child(sprite)
	sprite.set_frame_and_progress(1, 0.25)
	texture_ok = texture_ok and image_rows.get_typed_class_name() == &"Texture2D" and image_rows.size() == 3 \
		and image_rows[0] == image_rows[2] and image_rows[0].get_width() == 8 * generation \
		and image_rows[1].get_width() == 16 * generation and frames.get_frame_texture(profile, sprite.frame) == image_rows[1] \
		and frames.get_frame_duration(profile, sprite.frame) == 2.0 and is_equal_approx(sprite.frame_progress, 0.25)
	texture_ok = config.call("apply_textures", gltf, frames, &"空") == true \
		and gltf.get_images().is_empty() and frames.get_frame_count(&"空") == 0 and texture_ok

	var stages := Node3D.new()
	stages.name = "Stages"
	host.add_child(stages)
	var empty := Node3D.new()
	empty.name = "EmptyStages"
	host.add_child(empty)
	var followers: Array[PathFollow3D] = []
	for index in 3:
		var path := Path3D.new()
		path.name = "Track%d" % index
		stages.add_child(path)
		var follower := PathFollow3D.new()
		follower.loop = false
		path.add_child(follower)
		followers.append(follower)
	var paths_ok: bool = config.call("apply_paths", host) == true
	for index in 3:
		var follow := followers[index]
		follow.progress_ratio = 0.5
		var length := float(8 * generation * (2 if index == 1 else 1))
		paths_ok = is_equal_approx(follow.get_parent().curve.get_baked_length(), length) \
			and is_equal_approx(follow.position.x, length / 2.0) and paths_ok

	var cells := TileMapLayer.new()
	var tile_set := TileSet.new()
	var scene_source := TileSetScenesCollectionSource.new()
	var tile_ok: bool = config.call("apply_tiles", scene_source, &"区域🎮") == true \
		and scene_source.get_scene_tiles_count() == 3 and not scene_source.has_scene_tile_id(1) \
		and scene_source.get_scene_tile_scene(0) == scene_source.get_scene_tile_scene(3)
	tile_set.add_source(scene_source, 7)
	cells.tile_set = tile_set
	host.add_child(cells)
	for index in [0, 2, 3]:
		cells.set_cell(Vector2i(index, 0), 7, Vector2i.ZERO, index)
	await process_frame
	await process_frame
	var values: Array[int] = []
	var doomed := [host.get_instance_id()]
	for node in cells.get_children():
		if node.has_meta(&"row_scale"):
			values.append(node.get_meta(&"row_scale"))
			doomed.append(node.get_instance_id())
	values.sort()
	tile_ok = tile_ok and values == [generation, generation, 2 * generation] \
		and cells.get_cell_alternative_tile(Vector2i(2, 0)) == 2
	var labels := Node.new()
	host.add_child(labels)
	for index in 4:
		var label := Label.new()
		label.name = "Label%d" % index
		label.label_settings = _asset(4, 1)
		labels.add_child(label)
	var labels_ok: bool = config.call("apply_labels", labels, "界面 🎮") == true \
		and config.call("apply_labels", labels, "empty") == true \
		and config.call("apply_labels", labels, "missing") == false
	var first := (labels.get_child(0) as Label).label_settings
	var cleared := (labels.get_child(1) as Label).label_settings == null
	var second := (labels.get_child(2) as Label).label_settings
	var last := (labels.get_child(3) as Label).label_settings
	labels_ok = labels_ok and cleared and first != null and second != null and first == last \
		and first.font_size == 16 * generation and second.outline_size == 2 * generation
	host.free()
	var nodes_gone := doomed.size() == 4 and doomed.all(func(id: int): return not is_instance_id_valid(id))
	print("NATIVE_RESOURCE_ROWS_APPLICATION audio=", audio_ok, " textures=", texture_ok,
		" paths=", paths_ok, " scene_tiles=", tile_ok, " labels=", labels_ok, " removed=", nodes_gone)
	return audio_ok and texture_ok and paths_ok and tile_ok and labels_ok and nodes_gone


func _roundtrip(config: Resource, extension: String, generation: int) -> bool:
	var path := "res://native-resource-rows-%d.%s" % [OS.get_process_id(), extension]
	if ResourceSaver.save(config, path) != OK:
		return false
	var restored := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var removed := DirAccess.remove_absolute(path) == OK
	if restored == null or not removed:
		return false
	for row in ROWS:
		var stored: Variant = restored.get(row[0])
		if not stored is Dictionary:
			return false
		if generation == 0:
			if not _matches(stored, row, {}):
				return false
		else:
			var items: Variant = stored.get(row[3])
			var second_index := 2 if row[5] else 1
			if not items is Array or items.size() <= second_index:
				return false
			var first: Variant = items[0]
			var second: Variant = items[second_index]
			if not first is Resource or not second is Resource or first.resource_name != "First-%d" % generation \
					or second.resource_name != "Second-%d" % generation \
					or not _matches(stored, row, _entries(row, first.get_instance_id(), second.get_instance_id(), true)):
				return false
	if generation == 0:
		return true
	return await _apply(restored, generation)


func _rejected(config: Resource, field: StringName, invalid: Variant) -> bool:
	var expression := Expression.new()
	if expression.parse("replace_" + str(field) + "(value)", ["value"]) != OK:
		return false
	expression.execute([invalid], config, false)
	return expression.has_execute_failed()


func _stale_id() -> int:
	var asset := Curve3D.new()
	return asset.get_instance_id()


func _reject(config: Resource) -> bool:
	var refused := 0
	for row in ROWS:
		var original: Dictionary = config.get(row[0])
		var valid: Array = original[row[3]]
		var first: Resource = valid[0]
		var second: Resource = valid[2 if row[5] else 1]
		var expected := _entries(row, first.get_instance_id(), second.get_instance_id(), true)
		var invalid := [
			{row[3]: valid, row[4]: _inner(row, [], &"Resource")},
			{row[3]: valid, row[4]: [first, StyleBoxFlat.new()]},
			{row[3]: valid, row[4]: Array([], TYPE_STRING, "", null)},
			{row[3]: valid, row[4]: PackedByteArray()},
			{row[3]: valid, row[4]: null},
			_outer(row, {}, TYPE_STRING_NAME if row[1] == TYPE_STRING else TYPE_STRING),
			{StringName(row[3]) if row[1] == TYPE_STRING else str(row[3]): valid},
		]
		if not row[5]:
			invalid.append({row[3]: [first, null]})
		if row[0] == &"textures":
			var groups: Dictionary = {}
			var oversized: Array = []
			for index in 257:
				groups[StringName(str(index))] = _inner(row)
				oversized.append(first)
			invalid.append(_outer(row, groups))
			invalid.append(_outer(row, {row[3]: _inner(row, oversized)}))
			oversized.pop_back()
			var full_row := _inner(row, oversized)
			var aggregate: Dictionary = {}
			var full_expected: Dictionary = {}
			var expected_ids: Array = []
			expected_ids.resize(256)
			expected_ids.fill(first.get_instance_id())
			for index in 16:
				var key := StringName(str(index))
				aggregate[key] = full_row
				full_expected[key] = expected_ids
			if not _matches(config.call("echo_textures", _outer(row, aggregate)), row, full_expected):
				return false
			print("NATIVE_RESOURCE_ROWS_BOUNDARY inner_slots=256 total_slots=4096 accepted=true")
			aggregate[&"overflow"] = full_row
			invalid.append(_outer(row, aggregate))
		if row[0] == &"labels":
			var longest := "界".repeat(256)
			if not _matches(config.call("echo_labels", {longest: [first]}), row, {longest: [first.get_instance_id()]}):
				return false
			invalid.append({row[3]: valid, longest + "界": valid})
		if row[0] == &"paths":
			var script := GDScript.new()
			script.source_code = "extends Curve3D\n"
			if script.reload() != OK:
				return false
			invalid.append({row[3]: valid, row[4]: Array([], TYPE_OBJECT, &"Curve3D", script)})
		for bad in invalid:
			config.set(row[0], bad)
			if not _matches(config.get(row[0]), row, expected) or not _rejected(config, row[0], bad) \
					or not _matches(config.get(row[0]), row, expected):
				return false
			refused += 1
		var sample := {row[3]: [first.get_instance_id()]}
		var derived := _outer(row, {row[3]: _inner(row, [first], first.get_class())})
		if not _matches(config.call("echo_" + str(row[0]), derived), row, sample) \
				or not _matches(config.call("echo_" + str(row[0]), {row[3]: [first]}), row, sample):
			return false
	var paths: Dictionary = config.get(&"paths")
	var first_curve: Curve3D = paths[^"Stages"][0]
	var dead := _stale_id()
	var rollback: bool = not is_instance_id_valid(dead) and config.call("test_stale_row", first_curve, dead) == true
	var collision: bool = config.call("test_path_collision", first_curve) == true
	var detached: bool = config.call("test_detached_rows") == true and config.get(&"paths") == paths
	print("NATIVE_RESOURCE_ROWS_REFUSALS properties=", refused, " methods=", refused,
		" staged_rollback=", rollback, " path_collision=", collision, " kotlin_snapshot=", detached)
	return refused == 42 and rollback and collision and detached


func _collect() -> void:
	var path := "res://scripts/BuildProfileLifetime.cs"
	if ResourceLoader.exists(path):
		var helper := Node.new()
		helper.set_script(load(path))
		for _frame in 3:
			helper.call("CollectWrappers")
			await process_frame
		helper.free()
	await process_frame


func _alive(refs: Array) -> bool:
	return refs.all(func(ref: WeakRef): return ref.get_ref() != null)


func _released(refs: Array) -> bool:
	for _attempt in 8:
		await _collect()
		if refs.all(func(ref: WeakRef): return ref.get_ref() == null):
			return true
		await create_timer(0.025).timeout
	return false


func _run() -> void:
	var script := load(SOURCE) as Script
	var config := script.new() as Resource if script and script.can_instantiate() else null
	if config == null:
		print("NATIVE_RESOURCE_ROWS_RESULT failures=1")
		quit(1)
		return
	var defaults := true
	for row in ROWS:
		defaults = _matches(config.get(row[0]), row, {}) and defaults
	var first := _seed(config, 1, false)
	await _collect()
	var retained := _alive(first.refs)
	var applied := await _apply(config, 1)
	var second := _seed(config, 2, true)
	var released := (await _released(first.refs)) and _alive(second.refs)
	applied = (await _apply(config, 2)) and applied
	var text := await _roundtrip(config, "tres", 2)
	var binary := await _roundtrip(config, "res", 2)
	var strict := true
	if not OS.get_cmdline_user_args().has("--shared"):
		strict = _reject(config)
		print("NATIVE_RESOURCE_ROWS_KOTLIN malformed_atomic=", strict)
	for row in ROWS:
		config.set(row[0], _outer(row))
	released = (await _released(second.refs)) and released
	var cleared := await _roundtrip(config, "res", 0)
	var third := _seed(config, 3, false)
	await _collect()
	retained = _alive(third.refs) and retained
	third.refs.append(weakref(config))
	config = null
	var cleanup := await _released(third.refs)
	var methods: bool = first.methods and second.methods and third.methods
	var detached: bool = first.detached and second.detached and third.detached
	var passed: bool = defaults and methods and detached and retained and applied and released \
		and text and binary and strict and cleared and cleanup
	print("NATIVE_RESOURCE_ROWS_SHARED defaults=", defaults, " methods=", methods, " detached=", detached,
		" retained=", retained, " applied=", applied, " released=", released, " text=", text, " binary=", binary,
		" cleared=", cleared, " cleanup=", cleanup)
	print("NATIVE_RESOURCE_ROWS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
