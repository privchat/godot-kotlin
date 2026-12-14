extends SceneTree

const SOURCE := "res://scripts/kotlin_path_keyed_sprite_textures.kt"
const FIELD := &"textures"
const LEFT := ^"World/图标🎮"
const RIGHT := ^"HUD/图标🎮"
const OTHER := ^"Other"
const EDIT_COLOR := Color(0.5, 0.25, 0.125)


func _initialize() -> void:
	_probe.call_deferred()


func _map(values: Dictionary, value_class: String = "Texture2D") -> Dictionary:
	return Dictionary(values, TYPE_NODE_PATH, "", null, TYPE_OBJECT, StringName(value_class), null)


func _matches(value: Variant, expected: Dictionary) -> bool:
	if not value is Dictionary or value.get_typed_key_builtin() != TYPE_NODE_PATH \
			or value.get_typed_value_builtin() != TYPE_OBJECT or value.get_typed_value_class_name() != &"Texture2D" \
			or value.size() != expected.size():
		return false
	for key in value:
		if typeof(key) != TYPE_NODE_PATH or not expected.has(key):
			return false
		var actual: Variant = value[key]
		if expected[key] == 0:
			if actual != null:
				return false
		elif not actual is Texture2D or actual.get_instance_id() != expected[key]:
			return false
	return true


func _texture(name: String, color: Color) -> GradientTexture2D:
	var gradient := Gradient.new()
	gradient.colors = PackedColorArray([color, Color.BLACK])
	var texture := GradientTexture2D.new()
	texture.resource_name = name
	texture.gradient = gradient
	texture.width = 32
	texture.height = 16
	return texture


func _seed(resource: Resource) -> Array:
	var texture := _texture("Shared", Color.WHITE)
	var id := texture.get_instance_id()
	var input := _map({LEFT: texture, RIGHT: texture})
	var expected := {LEFT: id, RIGHT: id}
	var methods := _matches(resource.call("echo_required", input), expected) \
		and _matches(resource.call("echo_textures", _map({LEFT: texture, RIGHT: null})), {LEFT: id, RIGHT: 0})
	resource.call("replace_textures", input)
	input.clear()
	var output: Dictionary = resource.get(FIELD)
	output.clear()
	return [weakref(texture), id, methods, _matches(resource.get(FIELD), expected), weakref(texture.gradient)]


func _sprite(parent: Node) -> Sprite2D:
	var branch := Node2D.new()
	branch.name = "World"
	parent.add_child(branch)
	var sprite := Sprite2D.new()
	sprite.name = "图标🎮"
	branch.add_child(sprite)
	return sprite


func _icon(parent: Node) -> TextureRect:
	var branch := Control.new()
	branch.name = "HUD"
	parent.add_child(branch)
	var icon := TextureRect.new()
	icon.name = "图标🎮"
	branch.add_child(icon)
	return icon


func _applied(left: Sprite2D, right: TextureRect, id: int) -> bool:
	return left.texture != null and right.texture != null \
		and left.texture.get_instance_id() == id and right.texture.get_instance_id() == id


func _replace(resource: Resource, scene: Node, left: Sprite2D, right: TextureRect, old: int, viewport: SubViewport) -> Array:
	var texture := _texture("Edit", EDIT_COLOR)
	resource.set(FIELD, _map({LEFT: texture, OTHER: texture}))
	var refused: bool = resource.call("apply_textures", scene) == false and _applied(left, right, old)
	var preserved := await _frame(viewport, "declined", Color.WHITE, Color.WHITE)
	resource.set(FIELD, _map({LEFT: texture, RIGHT: null}))
	var applied: bool = resource.call("apply_textures", scene) == true \
		and left.texture == texture and right.texture == null
	return [weakref(texture), texture.get_instance_id(), applied, refused, weakref(texture.gradient), preserved]


func _pixel_matches(actual: Color, expected: Color) -> bool:
	return absf(actual.r - expected.r) < 0.035 and absf(actual.g - expected.g) < 0.035 \
		and absf(actual.b - expected.b) < 0.035 and actual.a == expected.a


func _frame(viewport: SubViewport, stage: String, left: Color, right: Color) -> bool:
	if viewport == null:
		return true
	for count in 3:
		await process_frame
	RenderingServer.force_draw(false)
	var image := viewport.get_texture().get_image()
	if image == null or image.get_size() != viewport.size:
		return false
	image.convert(Image.FORMAT_RGBA8)
	var split := image.get_width() >> 1
	var matches := true
	for y in image.get_height():
		for x in image.get_width():
			var expected := left if x < split else right
			var factor := 1.0 - float(x % split) / float(split - 1)
			expected = Color(expected.r * factor, expected.g * factor, expected.b * factor, expected.a)
			matches = _pixel_matches(image.get_pixel(x, y), expected) and matches
	var directory := OS.get_environment("GODOT_KOTLIN_SHOT_DIR")
	var digest := HashingContext.new()
	digest.start(HashingContext.HASH_SHA256)
	digest.update(image.get_data())
	print("PATH_KEYED_SPRITE_GPU step=", stage, " matches=", matches, " sha256=", digest.finish().hex_encode())
	return matches and not directory.is_empty() and image.save_png(directory.path_join(stage + ".png")) == OK


func _roundtrip(resource: Resource, format: String, expected_empty: bool) -> bool:
	var path := "res://path-keyed-sprite-textures-%s.%s" % [OS.get_process_id(), format]
	if ResourceSaver.save(resource, path) != OK:
		return false
	var restored := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var removed := DirAccess.remove_absolute(path) == OK
	if restored == null or not removed:
		return false
	var map: Dictionary = restored.get(FIELD)
	if expected_empty:
		return _matches(map, {})
	var texture: Variant = map.get(LEFT)
	return texture is GradientTexture2D and texture.resource_name == "Edit" \
		and texture.get_width() == 32 and texture.get_height() == 16 \
		and texture.gradient != null and texture.gradient.sample(0.0) == EDIT_COLOR \
		and texture.gradient.sample(0.5) == Color(0.25, 0.125, 0.0625) \
		and _matches(map, {LEFT: texture.get_instance_id(), RIGHT: 0})


func _reject_inputs(resource: Resource, texture: Texture2D, id: int) -> bool:
	var too_many: Dictionary = {}
	for index in 257:
		too_many[NodePath(str(index))] = null
	for invalid in [
		null, {str(LEFT): texture}, {LEFT: texture, RIGHT: StandardMaterial3D.new()},
		{LEFT: texture, RIGHT: 7}, _map({}, "Resource"), _map({}, "Material"), too_many,
		{NodePath("🎮".repeat(257)): texture}, Dictionary({}, TYPE_STRING, "", null, TYPE_OBJECT, "Texture2D", null),
	]:
		resource.set(FIELD, invalid)
		if not _matches(resource.get(FIELD), {LEFT: id, RIGHT: 0}):
			return false
	var subclass := _map({LEFT: texture}, "GradientTexture2D")
	return _matches(resource.call("echo_required", subclass), {LEFT: id}) \
		and _matches(resource.call("echo_textures", _map({})), {})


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


func _attach_orphan(resource: Resource) -> Array[WeakRef]:
	var orphan := _texture("Only in export", Color.BLACK)
	resource.set(FIELD, _map({LEFT: orphan}))
	return [weakref(orphan), weakref(orphan.gradient)]


func _probe() -> void:
	var script := load(SOURCE) as Script
	var resource := script.new() as Resource if script and script.can_instantiate() else null
	if resource == null:
		print("PATH_KEYED_SPRITE_TEXTURES_RESULT failures=1")
		quit(1)
		return
	var defaults := _matches(resource.get(FIELD), {})
	var seeded := _seed(resource)
	await _collect_wrappers()
	var retained: bool = seeded[0].get_ref() != null and seeded[4].get_ref() != null and _matches(resource.get(FIELD), {LEFT: seeded[1], RIGHT: seeded[1]})
	var arguments := OS.get_cmdline_user_args()
	var rd := "--require-rendering-device" in arguments
	var gl := "--require-opengl" in arguments
	var gpu := rd or gl
	var unavailable := (rd and RenderingServer.get_rendering_device() == null) or (gl and (
			DisplayServer.get_name() == "headless" or RenderingServer.get_current_rendering_driver_name() != "opengl3"))
	if unavailable:
		push_error("Path-keyed texture frames require a rendering device")
		quit(1)
		return
	var viewport: SubViewport
	if gpu:
		var container := SubViewportContainer.new()
		viewport = SubViewport.new()
		viewport.size = Vector2i(64, 16)
		viewport.transparent_bg = true
		viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
		root.add_child(container)
		container.add_child(viewport)
	var scene := Node2D.new()
	var parent: Node = viewport if gpu else root
	parent.add_child(scene)
	var left := _sprite(scene)
	var right := _icon(scene)
	if gpu:
		left.centered = false
		left.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
		right.position.x = 32
		right.size = Vector2(32, 16)
		right.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	var other := Node2D.new()
	other.name = "Other"
	scene.add_child(other)
	var blank := Color(0, 0, 0, 0)
	var initial_frame := await _frame(viewport, "initial", blank, blank)
	var applied: bool = resource.call("apply_textures", scene) == true and _applied(left, right, seeded[1])
	var assigned_frame := await _frame(viewport, "assigned", Color.WHITE, Color.WHITE)
	var replaced := await _replace(resource, scene, left, right, seeded[1], viewport)
	var replaced_frame := await _frame(viewport, "replaced", EDIT_COLOR, blank)
	applied = applied and replaced[2]
	await _collect_wrappers()
	var released: bool = seeded[0].get_ref() == null and seeded[4].get_ref() == null \
		and replaced[0].get_ref() != null and replaced[4].get_ref() != null
	var text := _roundtrip(resource, "tres", false)
	var binary := _roundtrip(resource, "res", false)
	var strict := true
	if not OS.get_cmdline_user_args().has("--shared"):
		strict = _reject_inputs(resource, left.texture, replaced[1])
		print("PATH_KEYED_SPRITE_TEXTURES_KOTLIN malformed_atomic=", strict)
	resource.set(FIELD, _map({LEFT: null, RIGHT: null}))
	var cleared: bool = _matches(resource.get(FIELD), {LEFT: 0, RIGHT: 0}) \
		and left.texture != null and resource.call("apply_textures", scene) == true \
		and left.texture == null and right.texture == null
	var cleared_frame := await _frame(viewport, "cleared", blank, blank)
	await _collect_wrappers()
	released = released and replaced[0].get_ref() == null and replaced[4].get_ref() == null
	resource.set(FIELD, _map({}))
	cleared = _matches(resource.get(FIELD), {}) and _roundtrip(resource, "res", true) and cleared

	var orphan := _attach_orphan(resource)
	await _collect_wrappers()
	retained = retained and orphan.all(func(ref: WeakRef): return ref.get_ref() != null)
	var refs := [weakref(resource), weakref(scene), weakref(left), weakref(right), orphan[0], orphan[1]]
	resource = null
	scene.free()
	if gpu:
		viewport.get_parent().free()
	await _collect_wrappers()
	var cleanup := refs.all(func(ref: WeakRef): return ref.get_ref() == null)
	var passed: bool = defaults and seeded[2] and seeded[3] and retained and applied and replaced[3] \
		and released and text and binary and strict and cleared and cleanup \
		and initial_frame and assigned_frame and replaced[5] and replaced_frame and cleared_frame
	print("PATH_KEYED_SPRITE_TEXTURES_SHARED defaults=", defaults, " methods=", seeded[2],
		" detached=", seeded[3], " retained=", retained, " applied=", applied, " refused=", replaced[3],
		" released=", released, " text=", text, " binary=", binary, " cleared=", cleared, " cleanup=", cleanup)
	print("PATH_KEYED_SPRITE_TEXTURES_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
