extends SceneTree

const SOURCE := "res://scripts/kotlin_path_keyed_material_overrides.kt"
const FIELD := &"overrides"
const LEFT := ^"左/模型🎮"
const RIGHT := ^"右/模型🎮"
const OTHER := ^"Other"
const EDIT_COLOR := Color(0.5, 0.25, 0.125)


func _initialize() -> void:
	_probe.call_deferred()


func _map(values: Dictionary, value_class: String = "Material") -> Dictionary:
	return Dictionary(values, TYPE_NODE_PATH, "", null, TYPE_OBJECT, StringName(value_class), null)


func _matches(value: Variant, expected: Dictionary) -> bool:
	if not value is Dictionary or value.get_typed_key_builtin() != TYPE_NODE_PATH \
			or value.get_typed_value_builtin() != TYPE_OBJECT or value.get_typed_value_class_name() != &"Material" \
			or value.size() != expected.size():
		return false
	for key in value:
		if typeof(key) != TYPE_NODE_PATH or not expected.has(key):
			return false
		var actual: Variant = value[key]
		if expected[key] == 0:
			if actual != null:
				return false
		elif not actual is Material or actual.get_instance_id() != expected[key]:
			return false
	return true


func _material(name: String, color: Color) -> StandardMaterial3D:
	var material := StandardMaterial3D.new()
	material.resource_name = name
	material.albedo_color = color
	material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	return material


func _seed(resource: Resource) -> Array:
	var material := _material("Shared", Color.WHITE)
	var id := material.get_instance_id()
	var input := _map({LEFT: material, RIGHT: material})
	var expected := {LEFT: id, RIGHT: id}
	var methods := _matches(resource.call("echo_required", input), expected) \
		and _matches(resource.call("echo_overrides", _map({LEFT: material, RIGHT: null})), {LEFT: id, RIGHT: 0})
	resource.call("replace_overrides", input)
	input.clear()
	var output: Dictionary = resource.get(FIELD)
	output.clear()
	return [weakref(material), id, methods, _matches(resource.get(FIELD), expected)]


func _mesh(parent: Node, name: String) -> MeshInstance3D:
	var branch := Node3D.new()
	branch.name = name
	parent.add_child(branch)
	var mesh := MeshInstance3D.new()
	mesh.name = "模型🎮"
	branch.add_child(mesh)
	return mesh


func _applied(left: MeshInstance3D, right: MeshInstance3D, id: int) -> bool:
	return left.material_override != null and right.material_override != null \
		and left.material_override.get_instance_id() == id and right.material_override.get_instance_id() == id


func _replace(resource: Resource, scene: Node, left: MeshInstance3D, right: MeshInstance3D, old: int, viewport: SubViewport) -> Array:
	var material := _material("Edit", EDIT_COLOR)
	resource.set(FIELD, _map({LEFT: material, OTHER: material}))
	var refused: bool = resource.call("apply_overrides", scene) == false and _applied(left, right, old)
	var preserved := await _frame(viewport, "declined", Color.WHITE, Color.WHITE)
	resource.set(FIELD, _map({LEFT: material, RIGHT: null}))
	var applied: bool = resource.call("apply_overrides", scene) == true \
		and left.material_override == material and right.material_override == null
	return [weakref(material), material.get_instance_id(), applied, refused, preserved]


func _show_mesh(instance: MeshInstance3D, x: float, color: Color) -> void:
	var quad := QuadMesh.new()
	quad.size = Vector2(1.5, 1.5)
	quad.material = _material("Base", color)
	instance.mesh = quad
	instance.position.x = x


func _frame(viewport: SubViewport, stage: String, left: Color, right: Color) -> bool:
	if viewport == null:
		return true
	for frame in 3:
		await process_frame
	RenderingServer.force_draw(false)
	var image := viewport.get_texture().get_image()
	if image == null or image.get_size() != viewport.size:
		return false
	image.convert(Image.FORMAT_RGBA8)
	var matches := true
	for y in image.get_height():
		for x in image.get_width():
			var expected := Color(0, 0, 0, 0)
			if y >= 4 and y < 28:
				if x >= 4 and x < 28:
					expected = left
				elif x >= 36 and x < 60:
					expected = right
			var pixel := image.get_pixel(x, y)
			matches = absf(pixel.r - expected.r) < 0.035 and absf(pixel.g - expected.g) < 0.035 \
				and absf(pixel.b - expected.b) < 0.035 and pixel.a == expected.a and matches
	var directory := OS.get_environment("GODOT_KOTLIN_SHOT_DIR")
	var digest := HashingContext.new()
	digest.start(HashingContext.HASH_SHA256)
	digest.update(image.get_data())
	print("PATH_KEYED_MATERIAL_GPU step=", stage, " matches=", matches, " sha256=", digest.finish().hex_encode())
	return matches and not directory.is_empty() and image.save_png(directory.path_join(stage + ".png")) == OK


func _roundtrip(resource: Resource, format: String, expected_empty: bool) -> bool:
	var path := "res://path-keyed-material-overrides-%s.%s" % [OS.get_process_id(), format]
	if ResourceSaver.save(resource, path) != OK:
		return false
	var restored := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var removed := DirAccess.remove_absolute(path) == OK
	if restored == null or not removed:
		return false
	var map: Dictionary = restored.get(FIELD)
	if expected_empty:
		return _matches(map, {})
	var material: Variant = map.get(LEFT)
	return material is StandardMaterial3D and material.resource_name == "Edit" and material.albedo_color == EDIT_COLOR \
		and _matches(map, {LEFT: material.get_instance_id(), RIGHT: 0})


func _reject_inputs(resource: Resource, material: Material, id: int) -> bool:
	var too_many: Dictionary = {}
	for index in 257:
		too_many[NodePath(str(index))] = null
	for invalid in [
		null, {str(LEFT): material}, {LEFT: material, RIGHT: BoxMesh.new()},
		{LEFT: material, RIGHT: 7}, _map({}, "Resource"), _map({}, "Texture2D"), too_many,
		{NodePath("🎮".repeat(257)): material}, Dictionary({}, TYPE_STRING, "", null, TYPE_OBJECT, "Material", null),
	]:
		resource.set(FIELD, invalid)
		if not _matches(resource.get(FIELD), {LEFT: id, RIGHT: 0}):
			return false
	var subclass := _map({LEFT: material}, "StandardMaterial3D")
	return _matches(resource.call("echo_required", subclass), {LEFT: id}) \
		and _matches(resource.call("echo_overrides", _map({})), {})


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


func _attach_orphan(resource: Resource) -> WeakRef:
	var orphan := _material("Only in export", Color.BLACK)
	resource.set(FIELD, _map({LEFT: orphan}))
	return weakref(orphan)


func _probe() -> void:
	var script := load(SOURCE) as Script
	var resource := script.new() as Resource if script and script.can_instantiate() else null
	if resource == null:
		print("PATH_KEYED_MATERIAL_OVERRIDES_RESULT failures=1")
		quit(1)
		return
	var defaults := _matches(resource.get(FIELD), {})
	var seeded := _seed(resource)
	await _collect_wrappers()
	var retained: bool = seeded[0].get_ref() != null and _matches(resource.get(FIELD), {LEFT: seeded[1], RIGHT: seeded[1]})
	var arguments := OS.get_cmdline_user_args()
	var rd := "--require-rendering-device" in arguments
	var gl := "--require-opengl" in arguments
	var gpu := rd or gl
	var unavailable := (rd and RenderingServer.get_rendering_device() == null) or (gl and (
			DisplayServer.get_name() == "headless" or RenderingServer.get_current_rendering_driver_name() != "opengl3"))
	if unavailable:
		push_error("Path-keyed material frames require a rendering device")
		quit(1)
		return
	var viewport: SubViewport
	if gpu:
		var container := SubViewportContainer.new()
		viewport = SubViewport.new()
		viewport.size = Vector2i(64, 32)
		viewport.transparent_bg = true
		viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
		root.add_child(container)
		container.add_child(viewport)
	var scene := Node3D.new()
	var parent: Node = viewport if gpu else root
	parent.add_child(scene)
	var left := _mesh(scene, "左")
	var right := _mesh(scene, "右")
	if gpu:
		_show_mesh(left, -1, Color.RED)
		_show_mesh(right, 1, Color.LIME)
		var camera := Camera3D.new()
		camera.projection = Camera3D.PROJECTION_ORTHOGONAL
		camera.size = 2.0
		camera.position.z = 3
		scene.add_child(camera)
		camera.make_current()
	var other := Node3D.new()
	other.name = "Other"
	scene.add_child(other)
	var initial_frame := await _frame(viewport, "initial", Color.RED, Color.LIME)
	var applied: bool = resource.call("apply_overrides", scene) == true and _applied(left, right, seeded[1])
	var assigned_frame := await _frame(viewport, "assigned", Color.WHITE, Color.WHITE)
	var replaced := await _replace(resource, scene, left, right, seeded[1], viewport)
	var replaced_frame := await _frame(viewport, "replaced", EDIT_COLOR, Color.LIME)
	applied = applied and replaced[2]
	await _collect_wrappers()
	var released: bool = seeded[0].get_ref() == null and replaced[0].get_ref() != null
	var text := _roundtrip(resource, "tres", false)
	var binary := _roundtrip(resource, "res", false)
	var strict := true
	if not OS.get_cmdline_user_args().has("--shared"):
		strict = _reject_inputs(resource, left.material_override, replaced[1])
		print("PATH_KEYED_MATERIAL_OVERRIDES_KOTLIN malformed_atomic=", strict)
	resource.set(FIELD, _map({LEFT: null, RIGHT: null}))
	var cleared: bool = _matches(resource.get(FIELD), {LEFT: 0, RIGHT: 0}) \
		and left.material_override != null and resource.call("apply_overrides", scene) == true \
		and left.material_override == null and right.material_override == null
	var cleared_frame := await _frame(viewport, "cleared", Color.RED, Color.LIME)
	await _collect_wrappers()
	released = released and replaced[0].get_ref() == null
	resource.set(FIELD, _map({}))
	cleared = _matches(resource.get(FIELD), {}) and _roundtrip(resource, "res", true) and cleared

	var orphan := _attach_orphan(resource)
	await _collect_wrappers()
	retained = retained and orphan.get_ref() != null
	var refs := [weakref(resource), weakref(scene), weakref(left), weakref(right), orphan]
	resource = null
	scene.free()
	if gpu:
		viewport.get_parent().free()
	await _collect_wrappers()
	var cleanup := refs.all(func(ref: WeakRef): return ref.get_ref() == null)
	var passed: bool = defaults and seeded[2] and seeded[3] and retained and applied and replaced[3] \
		and released and text and binary and strict and cleared and cleanup \
		and initial_frame and assigned_frame and replaced[4] and replaced_frame and cleared_frame
	print("PATH_KEYED_MATERIAL_OVERRIDES_SHARED defaults=", defaults, " methods=", seeded[2],
		" detached=", seeded[3], " retained=", retained, " applied=", applied, " refused=", replaced[3],
		" released=", released, " text=", text, " binary=", binary, " cleared=", cleared, " cleanup=", cleanup)
	print("PATH_KEYED_MATERIAL_OVERRIDES_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
