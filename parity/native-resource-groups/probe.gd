extends SceneTree

const SOURCE := "res://scripts/kotlin_native_resource_groups.kt"
# Property, outer key type, inner key type, leaf class, active groups, empty group, resource key, optional NIL key.
const ROWS := [
	[&"animations", TYPE_NODE_PATH, TYPE_STRING_NAME, &"AnimationLibrary", ^"Anim", ^"AnimB", ^"AnimEmpty",
		&"profile🎮", &"remove"],
	[&"streams", TYPE_STRING_NAME, TYPE_NODE_PATH, &"AudioStream", &"day", &"night", &"empty",
		^"Speaker", ^"Muted"],
	[&"skins", TYPE_STRING_NAME, TYPE_STRING_NAME, &"StyleBox", &"Button", &"Label", &"Default",
		&"normal", null],
	[&"scenes", TYPE_NODE_PATH, TYPE_NODE_PATH, &"PackedScene", ^"Rooms", ^"Elsewhere", ^"Unused",
		^"Slot", null],
	[&"fonts", TYPE_STRING, TYPE_STRING, &"Font", "Button", "Label", "empty 🎮",
		"font", "retired"],
]


func _initialize() -> void:
	_run.call_deferred()


func _dict(entries: Dictionary, key_type: int, value_type: int, value_class: StringName = &"") -> Dictionary:
	return Dictionary(entries, key_type, "", null, value_type, value_class, null)


func _inner(row: Array, entries: Dictionary = {}, value_class: StringName = &"") -> Dictionary:
	return _dict(entries, row[2], TYPE_OBJECT, row[3] if value_class == &"" else value_class)


func _outer(row: Array, entries: Dictionary = {}) -> Dictionary:
	return _dict(entries, row[1], TYPE_DICTIONARY)


func _matches_group(value: Variant, row: Array, expected: Dictionary) -> bool:
	if not value is Dictionary or value.get_typed_key_builtin() != row[2] \
			or value.get_typed_value_builtin() != TYPE_OBJECT or value.get_typed_value_class_name() != row[3] \
			or value.get_typed_value_script() != null or value.size() != expected.size():
		return false
	for key in value:
		if typeof(key) != row[2] or not expected.has(key):
			return false
		var item: Variant = value[key]
		if (0 if item == null else item.get_instance_id()) != expected[key]:
			return false
	return true


func _matches(value: Variant, row: Array, expected: Dictionary) -> bool:
	if not value is Dictionary or value.get_typed_key_builtin() != row[1] \
			or value.get_typed_value_builtin() != TYPE_DICTIONARY or value.get_typed_value_class_name() != &"" \
			or value.get_typed_value_script() != null or value.size() != expected.size():
		return false
	for key in value:
		if typeof(key) != row[1] or not expected.has(key) or not _matches_group(value[key], row, expected[key]):
			return false
	return true


func _asset(index: int, generation: int) -> Resource:
	match index:
		0:
			var moves := AnimationLibrary.new()
			var clip := Animation.new()
			clip.length = 1.0
			var track := clip.add_track(Animation.TYPE_VALUE)
			clip.track_set_path(track, ^"Target:position:x")
			clip.track_insert_key(track, 0.0, 0.0)
			clip.track_insert_key(track, 1.0, float(8 * generation))
			moves.add_animation(&"move", clip)
			return moves
		1:
			var sound := AudioStreamWAV.new()
			sound.format = AudioStreamWAV.FORMAT_8_BITS
			sound.mix_rate = 8000
			sound.loop_mode = AudioStreamWAV.LOOP_FORWARD
			var bytes := PackedByteArray()
			bytes.resize(8000)
			bytes.fill(32 * generation)
			sound.data = bytes
			sound.loop_end = bytes.size()
			return sound
		2:
			var box := StyleBoxFlat.new()
			box.content_margin_left = 12.0 * generation
			return box
		3:
			var scene := PackedScene.new()
			var marker := Node2D.new()
			marker.name = "PackedMarker"
			marker.position = Vector2(3, 5) * generation
			var packed := scene.pack(marker) == OK
			marker.free()
			return scene if packed else null
		4:
			var font := SystemFont.new()
			font.font_weight = 100 * generation
			return font
	return null


func _groups(row: Array, cell: Variant, use_leaf_ids: bool) -> Dictionary:
	var first := {row[7]: cell}
	if row[8] != null:
		first[row[8]] = 0 if use_leaf_ids else null
	if use_leaf_ids:
		return {row[4]: first, row[5]: first.duplicate(), row[6]: {}}
	return _outer(row, {row[4]: _inner(row, first), row[5]: _inner(row, first), row[6]: _inner(row)})


func _seed(config: Resource, generation: int, setter: bool) -> Dictionary:
	var methods := true
	var detached := true
	var refs: Array[WeakRef] = []
	for index in ROWS.size():
		var row: Array = ROWS[index]
		var asset := _asset(index, generation)
		asset.resource_name = "Preset-%d" % generation
		refs.append(weakref(asset))
		var input := _groups(row, asset, false)
		var expected := _groups(row, asset.get_instance_id(), true)
		methods = _matches(config.call("echo_" + str(row[0]), input), row, expected) \
			and _matches(config.call("echo_" + str(row[0]), _outer(row)), row, {}) and methods
		if setter:
			config.set(row[0], input)
		else:
			config.call("replace_" + str(row[0]), input)
		input[row[4]].clear()
		input.clear()
		var output: Dictionary = config.get(row[0])
		output[row[5]].clear()
		output.clear()
		detached = _matches(config.get(row[0]), row, expected) and detached
	return {"methods": methods, "detached": detached, "refs": refs}


func _child(parent: Node, name: String) -> Node2D:
	var node := Node2D.new()
	node.name = name
	parent.add_child(node)
	return node


func _apply(config: Resource, generation: int) -> bool:
	var host := Node2D.new()
	root.add_child(host)
	var target := _child(host, "Target")
	var players: Array[AnimationPlayer] = []
	for name in ["Anim", "AnimB", "AnimEmpty"]:
		var player := AnimationPlayer.new()
		player.name = name
		host.add_child(player)
		player.add_animation_library(&"remove", AnimationLibrary.new())
		players.append(player)
	var animated: bool = config.call("apply_animations", host) == true
	for player in players.slice(0, 2):
		animated = player.has_animation(&"profile🎮/move") and not player.has_animation_library(&"remove") and animated
		player.play(&"profile🎮/move")
		player.seek(0.5, true)
		animated = is_equal_approx(target.position.x, float(4 * generation)) and animated
		player.stop()
	animated = players[2].has_animation_library(&"remove") and not players[2].has_animation_library(&"profile🎮") and animated

	var speaker := AudioStreamPlayer.new()
	speaker.name = "Speaker"
	host.add_child(speaker)
	var silent := AudioStreamPlayer.new()
	silent.name = "Muted"
	silent.stream = _asset(1, 1)
	host.add_child(silent)
	silent.play()
	var sound: bool = config.call("apply_streams", host, &"day") == true and speaker.playing \
		and speaker.stream is AudioStreamWAV and speaker.stream.data[0] == 32 * generation \
		and silent.stream == null and not silent.playing
	speaker.stop()
	speaker.stream = null

	var theme := Theme.new()
	var styled: bool = config.call("apply_skins", theme) == true \
		and theme.has_stylebox(&"normal", &"Button") and theme.has_stylebox(&"normal", &"Label") \
		and theme.get_stylebox(&"normal", &"Button").get_minimum_size().x == 12.0 * generation

	theme.set_font(&"retired", &"Button", SystemFont.new())
	theme.set_font(&"retired", &"Label", SystemFont.new())
	var fonts: bool = config.call("apply_fonts", theme) == true \
		and theme.has_font(&"font", &"Button") and theme.has_font(&"font", &"Label") \
		and not theme.has_font(&"retired", &"Button") and not theme.has_font(&"retired", &"Label") \
		and not theme.get_type_list().has("empty 🎮")
	var themed_panel := Control.new()
	themed_panel.theme = theme
	host.add_child(themed_panel)
	var button := Button.new()
	var label := Label.new()
	themed_panel.add_child(button)
	themed_panel.add_child(label)
	var font := button.get_theme_font(&"font") as SystemFont
	fonts = fonts and font != null and font.font_weight == 100 * generation and label.get_theme_font(&"font") == font

	var first := _child(_child(host, "Rooms"), "Slot")
	var second := _child(_child(host, "Elsewhere"), "Slot")
	var unused := _child(host, "Unused")
	var spawned: bool = config.call("apply_scenes", host) == true and unused.get_child_count() == 0
	var ids := [host.get_instance_id()]
	for slot in [first, second]:
		var marker := slot.get_node_or_null(^"PackedMarker") as Node2D
		spawned = marker != null and marker.position == Vector2(3, 5) * generation and spawned
		if marker != null:
			ids.append(marker.get_instance_id())
	host.free()
	var cleaned := ids.size() == 3 and ids.all(func(id: int): return not is_instance_id_valid(id))
	print("NATIVE_RESOURCE_GROUPS_APPLICATION animation=", animated, " audio=", sound,
		" theme=", styled, " fonts=", fonts, " scene=", spawned, " removed=", cleaned)
	return animated and sound and styled and fonts and spawned and cleaned


func _roundtrip(config: Resource, extension: String, generation: int) -> bool:
	var path := "res://native-resource-groups-%d.%s" % [OS.get_process_id(), extension]
	if ResourceSaver.save(config, path) != OK:
		return false
	var restored := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var removed := DirAccess.remove_absolute(path) == OK
	if restored == null or not removed:
		return false
	for row in ROWS:
		var groups: Variant = restored.get(row[0])
		if not groups is Dictionary:
			return false
		if generation == 0:
			if not _matches(groups, row, {}):
				return false
		else:
			var group: Variant = groups.get(row[4])
			var asset: Variant = group.get(row[7]) if group is Dictionary else null
			if not asset is Resource or asset.resource_name != "Preset-%d" % generation \
					or not _matches(groups, row, _groups(row, asset.get_instance_id(), true)):
				return false
	return generation == 0 or _apply(restored, generation)


func _rejected(config: Resource, field: StringName, bad: Variant) -> bool:
	var expression := Expression.new()
	if expression.parse("replace_" + str(field) + "(value)", ["value"]) != OK:
		return false
	expression.execute([bad], config, false)
	return expression.has_execute_failed()


func _invalidate_id() -> int:
	var replacement := StyleBoxFlat.new()
	return replacement.get_instance_id()


func _budget_key(index: int, kind: int) -> Variant:
	return NodePath("Entry%d" % index) if kind == TYPE_NODE_PATH else StringName("Entry%d" % index)


func _reject(config: Resource) -> bool:
	var refused := 0
	for row in ROWS:
		var values: Dictionary = config.get(row[0])
		var asset: Resource = values[row[4]][row[7]]
		var expected := _groups(row, asset.get_instance_id(), true)
		var wrong_outer := TYPE_STRING_NAME if row[1] == TYPE_STRING else TYPE_STRING
		var wrong_inner := TYPE_STRING_NAME if row[2] == TYPE_STRING else TYPE_STRING
		var invalid := [
			{row[4]: values[row[4]], row[5]: _inner(row, {}, &"Resource")},
			{row[4]: values[row[4]], row[5]: {row[7]: Resource.new()}},
			{row[4]: values[row[4]], row[5]: null},
			{row[4]: values[row[4]], row[5]: _dict({}, wrong_inner, TYPE_OBJECT, row[3])},
			_dict({}, wrong_outer, TYPE_DICTIONARY),
			{row[4]: {StringName(row[7]) if row[2] == TYPE_STRING else str(row[7]): asset}},
		]
		if row[8] == null:
			invalid.append({row[4]: values[row[4]], row[5]: {row[7]: null}})
		if row[0] == &"skins":
			var many_groups: Dictionary = {}
			var many_leaves: Dictionary = {}
			for index in 257:
				many_groups[_budget_key(index, row[1])] = _inner(row)
				many_leaves[_budget_key(index, row[2])] = asset
			invalid.append(_outer(row, many_groups))
			invalid.append(_outer(row, {row[4]: _inner(row, many_leaves)}))
			many_leaves.erase(_budget_key(256, row[2]))
			var large_row := _inner(row, many_leaves)
			var aggregate: Dictionary = {}
			for index in 17:
				aggregate[_budget_key(index, row[1])] = large_row
			invalid.append(_outer(row, aggregate))
		if row[0] == &"fonts":
			var longest := "字".repeat(256)
			var on_limit := {longest: {longest: asset}}
			if not _matches(config.call("echo_fonts", on_limit), row, {longest: {longest: asset.get_instance_id()}}):
				return false
			invalid.append({row[4]: values[row[4]], longest + "字": {row[7]: asset}})
			invalid.append({row[4]: values[row[4]], row[5]: {longest + "字": asset}})
		for bad in invalid:
			config.set(row[0], bad)
			if not _matches(config.get(row[0]), row, expected) or not _rejected(config, row[0], bad) \
					or not _matches(config.get(row[0]), row, expected):
				return false
			refused += 1
		var good := _outer(row, {row[4]: _inner(row, {row[7]: asset}, asset.get_class())})
		if not _matches(config.call("echo_" + str(row[0]), good), row, {row[4]: {row[7]: asset.get_instance_id()}}):
			return false
	var row: Array = ROWS[2]
	var asset: Resource = config.get(row[0])[row[4]][row[7]]
	var stale := _invalidate_id()
	var rolled_back: bool = not is_instance_id_valid(stale) and config.call("test_stale_leaf", asset, stale) == true \
		and _matches(config.get(row[0]), row, _groups(row, asset.get_instance_id(), true))
	var isolated: bool = config.call("test_detached_map") == true and _matches(config.get(row[0]), row, _groups(row, asset.get_instance_id(), true))
	var packed: PackedScene = config.get(&"scenes")[^"Rooms"][^"Slot"]
	var collisions: bool = config.call("test_path_collisions", packed) == true
	print("NATIVE_RESOURCE_GROUPS_REFUSALS properties=", refused, " methods=", refused,
		" staged_rollback=", rolled_back, " kotlin_snapshot=", isolated, " path_collisions=", collisions)
	return refused == 37 and rolled_back and isolated and collisions


func _mixed_font_keys(config: Resource) -> bool:
	var font := SystemFont.new()
	var path_row := [null, TYPE_NODE_PATH, TYPE_STRING, &"Font"]
	var name_row := [null, TYPE_STRING, TYPE_STRING_NAME, &"Font"]
	var path_keys := _outer(path_row, {^"Button": _inner(path_row, {"font": font, "retired": null})})
	var name_keys := _outer(name_row, {"Label": _inner(name_row, {&"font": font, &"retired": null})})
	var path_matches := _matches(config.call("echo_path_fonts", path_keys), path_row,
		{^"Button": {"font": font.get_instance_id(), "retired": 0}})
	var name_matches := _matches(config.call("echo_named_fonts", name_keys), name_row,
		{"Label": {&"font": font.get_instance_id(), &"retired": 0}})
	print("NATIVE_RESOURCE_GROUPS_MIXED_FONTS path_string=", path_matches, " string_name=", name_matches)
	return path_matches and name_matches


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


func _all_alive(refs: Array) -> bool:
	return refs.all(func(ref: WeakRef): return ref.get_ref() != null)


func _all_dead(refs: Array) -> bool:
	return refs.all(func(ref: WeakRef): return ref.get_ref() == null)


func _released(refs: Array) -> bool:
	for _attempt in 8:
		await _collect()
		if _all_dead(refs):
			return true
		# Playback references are retired by the audio mixer after stopping.
		await create_timer(0.025).timeout
	return false


func _run() -> void:
	var script := load(SOURCE) as Script
	var config := script.new() as Resource if script and script.can_instantiate() else null
	if config == null:
		print("NATIVE_RESOURCE_GROUPS_RESULT failures=1")
		quit(1)
		return
	var defaults := true
	for row in ROWS:
		defaults = _matches(config.get(row[0]), row, {}) and defaults
	var first := _seed(config, 1, false)
	await _collect()
	var retained := _all_alive(first.refs)
	var applied := _apply(config, 1)
	var second := _seed(config, 2, true)
	var released := (await _released(first.refs)) and _all_alive(second.refs)
	applied = _apply(config, 2) and applied
	var text := _roundtrip(config, "tres", 2)
	var binary := _roundtrip(config, "res", 2)
	var strict := true
	if not OS.get_cmdline_user_args().has("--shared"):
		strict = _reject(config)
		print("NATIVE_RESOURCE_GROUPS_KOTLIN malformed_atomic=", strict)
	for row in ROWS:
		config.set(row[0], _outer(row))
	released = (await _released(second.refs)) and released
	var cleared := _roundtrip(config, "res", 0)
	var third := _seed(config, 3, false)
	await _collect()
	retained = _all_alive(third.refs) and retained
	var mixed := _mixed_font_keys(config)
	third.refs.append(weakref(config))
	config = null
	await _collect()
	var cleanup := _all_dead(third.refs)
	var methods: bool = first.methods and second.methods and third.methods and mixed
	var detached: bool = first.detached and second.detached and third.detached
	var passed: bool = defaults and methods and detached and retained and applied and released \
		and text and binary and strict and cleared and cleanup
	print("NATIVE_RESOURCE_GROUPS_SHARED defaults=", defaults, " methods=", methods, " detached=", detached,
		" retained=", retained, " applied=", applied, " released=", released, " text=", text, " binary=", binary,
		" cleared=", cleared, " cleanup=", cleanup)
	print("NATIVE_RESOURCE_GROUPS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
