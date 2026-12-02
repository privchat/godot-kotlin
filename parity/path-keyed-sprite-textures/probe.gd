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


func _replace(resource: Resource, scene: Node, left: Sprite2D, right: TextureRect, old: int) -> Array:
	var texture := _texture("Edit", EDIT_COLOR)
	resource.set(FIELD, _map({LEFT: texture, OTHER: texture}))
	var refused: bool = resource.call("apply_textures", scene) == false and _applied(left, right, old)
	resource.set(FIELD, _map({LEFT: texture, RIGHT: null}))
	var applied: bool = resource.call("apply_textures", scene) == true \
		and left.texture == texture and right.texture == null
	return [weakref(texture), texture.get_instance_id(), applied, refused, weakref(texture.gradient)]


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
	var scene := Node2D.new()
	root.add_child(scene)
	var left := _sprite(scene)
	var right := _icon(scene)
	var other := Node2D.new()
	other.name = "Other"
	scene.add_child(other)
	var applied: bool = resource.call("apply_textures", scene) == true and _applied(left, right, seeded[1])
	var replaced := _replace(resource, scene, left, right, seeded[1])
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
	await _collect_wrappers()
	var cleanup := refs.all(func(ref: WeakRef): return ref.get_ref() == null)
	var passed: bool = defaults and seeded[2] and seeded[3] and retained and applied and replaced[3] \
		and released and text and binary and strict and cleared and cleanup
	print("PATH_KEYED_SPRITE_TEXTURES_SHARED defaults=", defaults, " methods=", seeded[2],
		" detached=", seeded[3], " retained=", retained, " applied=", applied, " refused=", replaced[3],
		" released=", released, " text=", text, " binary=", binary, " cleared=", cleared, " cleanup=", cleanup)
	print("PATH_KEYED_SPRITE_TEXTURES_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
