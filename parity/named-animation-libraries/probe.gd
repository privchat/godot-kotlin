extends SceneTree

const SOURCE := "res://scripts/kotlin_named_animation_libraries.kt"
const FIELD := &"libraries"
const ACTIVE := &"角色🎮"
const AUX := &"备用"
const MOVE := &"移动"
const BACK := &"返回"
const MOVE_KEY := &"角色🎮/移动"
const BACK_KEY := &"角色🎮/返回"


func _initialize() -> void:
	_probe.call_deferred()


func _map(values: Dictionary, value_class: StringName = &"AnimationLibrary") -> Dictionary:
	return Dictionary(values, TYPE_STRING_NAME, "", null, TYPE_OBJECT, value_class, null)


func _matches(value: Variant, expected: Dictionary) -> bool:
	if not value is Dictionary or value.get_typed_key_builtin() != TYPE_STRING_NAME \
			or value.get_typed_value_builtin() != TYPE_OBJECT or value.get_typed_value_class_name() != &"AnimationLibrary" \
			or value.size() != expected.size():
		return false
	for key in value:
		if typeof(key) != TYPE_STRING_NAME or not expected.has(key):
			return false
		var actual: Variant = value[key]
		if expected[key] == 0:
			if actual != null:
				return false
		elif not actual is AnimationLibrary or actual.get_instance_id() != expected[key]:
			return false
	return true


func _clip(start: float, end: float) -> Animation:
	var animation := Animation.new()
	animation.length = 1.0
	var track := animation.add_track(Animation.TYPE_VALUE)
	animation.track_set_path(track, ^"Target:position:x")
	animation.track_insert_key(track, 0.0, start)
	animation.track_insert_key(track, 1.0, end)
	return animation


func _library(end: float) -> AnimationLibrary:
	var library := AnimationLibrary.new()
	library.add_animation(MOVE, _clip(0.0, end))
	library.add_animation(BACK, _clip(end, 0.0))
	return library


func _seed(resource: Resource) -> Array:
	var library := _library(8.0)
	var id := library.get_instance_id()
	var input := _map({ACTIVE: library, AUX: null})
	var expected := {ACTIVE: id, AUX: 0}
	var methods := _matches(resource.call("echo_libraries", input), expected)
	resource.call("replace_libraries", input)
	input.clear()
	var output: Dictionary = resource.get(FIELD)
	output.clear()
	return [weakref(library), weakref(library.get_animation(MOVE)), id, methods, _matches(resource.get(FIELD), expected)]


func _find_menu_item(menu: PopupMenu, key: StringName) -> int:
	for index in menu.item_count:
		var name: Variant = menu.get_item_metadata(index)
		if typeof(name) == TYPE_STRING_NAME and name == key and menu.get_item_text(index) == str(key):
			return index
	return -1


func _play_menu(menu: PopupMenu, player: AnimationPlayer, target: Node2D, expected: float) -> bool:
	var index := _find_menu_item(menu, MOVE_KEY)
	if index < 0:
		return false
	menu.id_pressed.emit(menu.get_item_id(index))
	player.advance(0.5)
	return is_equal_approx(target.position.x, expected)


func _roundtrip(resource: Resource, format: String, expected_empty: bool) -> bool:
	var path := "res://named-animation-libraries-%s.%s" % [OS.get_process_id(), format]
	if ResourceSaver.save(resource, path) != OK:
		return false
	var restored := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var removed := DirAccess.remove_absolute(path) == OK
	if restored == null or not removed:
		return false
	var map: Dictionary = restored.get(FIELD)
	if expected_empty:
		return _matches(map, {})
	var library: Variant = map.get(ACTIVE)
	if not library is AnimationLibrary or not _matches(map, {ACTIVE: library.get_instance_id(), AUX: 0}):
		return false
	var clip := library.get_animation(MOVE) as Animation
	return clip != null and clip.track_get_path(0) == ^"Target:position:x" and clip.track_get_key_value(0, 1) == 16.0


func _reject_inputs(resource: Resource, player: AnimationPlayer, expected: int) -> bool:
	var library := player.get_animation_library(ACTIVE)
	var too_many := {}
	for index in 257:
		too_many[StringName(str(index))] = null
	for invalid in [
		null, {str(ACTIVE): library}, {ACTIVE: library, AUX: Gradient.new()}, {ACTIVE: library, AUX: 7},
		_map({}, &"Resource"), _map({}, &"Material"), too_many, {StringName("🎮".repeat(257)): library},
		Dictionary({}, TYPE_NODE_PATH, "", null, TYPE_OBJECT, &"AnimationLibrary", null),
	]:
		resource.set(FIELD, invalid)
		if not _matches(resource.get(FIELD), {ACTIVE: expected, AUX: 0}):
			return false
	return _matches(resource.call("echo_libraries", _map({})), {})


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


func _replace(resource: Resource, player: AnimationPlayer, old: int) -> Array:
	var updated := _library(16.0)
	resource.set(FIELD, _map({ACTIVE: updated, &"bad/name": null}))
	var refused: bool = resource.call("apply_libraries", player) == false \
		and player.get_animation_library(ACTIVE).get_instance_id() == old
	resource.set(FIELD, _map({ACTIVE: updated, AUX: updated}))
	refused = refused and resource.call("apply_libraries", player) == false \
		and player.get_animation_library(ACTIVE).get_instance_id() == old
	resource.set(FIELD, _map({ACTIVE: updated, AUX: null}))
	var applied: bool = resource.call("apply_libraries", player) == true \
		and player.get_animation_library(ACTIVE) == updated
	return [weakref(updated), weakref(updated.get_animation(MOVE)), updated.get_instance_id(), applied, refused]


func _probe() -> void:
	var script := load(SOURCE) as Script
	var resource := script.new() as Resource if script and script.can_instantiate() else null
	if resource == null:
		print("NAMED_ANIMATION_LIBRARIES_RESULT failures=1")
		quit(1)
		return
	var defaults := _matches(resource.get(FIELD), {})
	var seeded := _seed(resource)
	await _collect_wrappers()
	var retained: bool = seeded[0].get_ref() != null and seeded[1].get_ref() != null
	var scene := Node2D.new()
	root.add_child(scene)
	var target := Node2D.new()
	target.name = "Target"
	scene.add_child(target)
	var player := AnimationPlayer.new()
	player.root_node = ^".."
	player.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	scene.add_child(player)
	var menu := PopupMenu.new()
	scene.add_child(menu)
	menu.id_pressed.connect(func(id: int):
		var name: Variant = menu.get_item_metadata(menu.get_item_index(id))
		if typeof(name) == TYPE_STRING_NAME:
			player.play(name, 0.0)
	)
	var applied: bool = resource.call("apply_libraries", player) == true \
		and player.get_animation_library(ACTIVE).get_instance_id() == seeded[2]
	var populated: bool = resource.call("populate_menu", player, menu) == true \
		and menu.item_count == 2 and _find_menu_item(menu, BACK_KEY) >= 0
	var played := _play_menu(menu, player, target, 4.0)
	player.queue(BACK_KEY)
	var queue: Variant = resource.call("queued_names", player)
	var queued: bool = queue is Array and queue.size() == 1 and typeof(queue[0]) == TYPE_STRING_NAME and queue[0] == BACK_KEY
	var strict := true
	if not OS.get_cmdline_user_args().has("--shared"):
		strict = resource.call("legacy_text", player, player.get_animation_library(ACTIVE)) == true
	player.stop()
	player.clear_queue()
	var replacement := _replace(resource, player, seeded[2])
	applied = applied and replacement[3]
	populated = resource.call("populate_menu", player, menu) == true and populated
	played = _play_menu(menu, player, target, 8.0) and played
	player.stop()
	await _collect_wrappers()
	var cleanup: bool = seeded[0].get_ref() == null and seeded[1].get_ref() == null
	var text := _roundtrip(resource, "tres", false)
	var binary := _roundtrip(resource, "res", false)
	if not OS.get_cmdline_user_args().has("--shared"):
		strict = _reject_inputs(resource, player, replacement[2]) and strict
		print("NAMED_ANIMATION_LIBRARIES_KOTLIN malformed_atomic=", strict)
	resource.set(FIELD, _map({ACTIVE: null, AUX: null}))
	var cleared: bool = resource.call("apply_libraries", player) == true and not player.has_animation_library(ACTIVE) \
		and resource.call("populate_menu", player, menu) == true and menu.item_count == 0
	await _collect_wrappers()
	cleanup = cleanup and replacement[0].get_ref() == null and replacement[1].get_ref() == null
	resource.set(FIELD, _map({}))
	cleared = _matches(resource.get(FIELD), {}) and _roundtrip(resource, "res", true) and cleared
	var refs := [weakref(resource), weakref(scene), weakref(player), weakref(menu)]
	resource = null
	scene.free()
	await _collect_wrappers()
	cleanup = cleanup and refs.all(func(ref: WeakRef): return ref.get_ref() == null)
	var passed: bool = defaults and seeded[3] and seeded[4] and retained and applied and populated and queued and played \
		and replacement[4] and text and binary and strict and cleared and cleanup
	print("NAMED_ANIMATION_LIBRARIES_SHARED defaults=", defaults, " methods=", seeded[3], " detached=", seeded[4],
		" retained=", retained, " applied=", applied, " menu=", populated, " queued=", queued, " played=", played,
		" refused=", replacement[4], " text=", text, " binary=", binary, " cleared=", cleared, " cleanup=", cleanup)
	print("NAMED_ANIMATION_LIBRARIES_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
