extends SceneTree

const BACKGROUND := Color.BLACK
const COLUMNS := [96, 240, 384]
const TOP := 77
const BOTTOM := 163

var viewport: SubViewport
var preview: MeshInstance3D
var default_pixel: Color
var frames_ok := true

class LocalRelay:
	extends Node

	func set_base(mesh: Mesh, index: int, material: Material) -> void:
		mesh.surface_set_material(index, material)

	func set_override(mesh: MeshInstance3D, index: int, material: Material) -> void:
		mesh.set_surface_override_material(index, material)

	func set_importer(mesh: ImporterMesh, index: int, material: Material) -> void:
		mesh.set_surface_material(index, material)

func _initialize() -> void:
	call_deferred("_run")

func _run() -> void:
	var arguments := OS.get_cmdline_user_args()
	var rd := "--require-rendering-device" in arguments
	var gl := "--require-opengl" in arguments
	var gpu := rd or gl
	if (rd and RenderingServer.get_rendering_device() == null) or (gl and (
			DisplayServer.get_name() == "headless" or RenderingServer.get_current_rendering_driver_name() != "opengl3")):
		quit(1)
		return
	var relay: Node
	if "--stock" in OS.get_cmdline_user_args():
		relay = LocalRelay.new()
	else:
		var script := load("res://scripts/kotlin_surface_material_slots.kt")
		if script == null or not script.can_instantiate():
			quit(1)
			return
		relay = script.new()
	root.add_child(relay)
	var mesh := ArrayMesh.new()
	var importer := ImporterMesh.new()
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = PackedVector3Array([Vector3.ZERO, Vector3.RIGHT, Vector3.UP])
	for surface in range(2):
		if gpu:
			arrays[Mesh.ARRAY_VERTEX] = _surface_vertices(0.72 if surface == 0 else -0.72)
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		importer.add_surface(Mesh.PRIMITIVE_TRIANGLES, arrays.duplicate())
	var a := MeshInstance3D.new()
	var b := MeshInstance3D.new()
	a.mesh = mesh
	b.mesh = mesh
	if gpu:
		_prepare_viewport(a, b, importer)
		await _capture("initial", [])
	else:
		root.add_child(a)
		root.add_child(b)
	var base := StandardMaterial3D.new()
	var override := StandardMaterial3D.new()
	var imported := StandardMaterial3D.new()
	var unaffected := StandardMaterial3D.new()
	if gpu:
		_color(base, Color.RED)
		_color(override, Color.GREEN)
		_color(imported, Color.BLUE)
		_color(unaffected, Color.YELLOW)
	var ids := [base.get_instance_id(), override.get_instance_id(), imported.get_instance_id()]
	var changes := [0]
	mesh.changed.connect(func() -> void: changes[0] += 1)
	relay.call("set_base", mesh, 0, base)
	relay.call("set_base", mesh, 1, unaffected)
	relay.call("set_override", a, 0, override)
	relay.call("set_importer", importer, 0, imported)
	relay.call("set_importer", importer, 1, unaffected)
	var before := importer.get_mesh()
	if gpu:
		preview.mesh = before
		await _capture("assigned", [Color.GREEN, Color.RED, Color.BLUE])
	var set_ok := a.get_active_material(0) == override and b.get_active_material(0) == base \
		and before.surface_get_material(0) == imported
	var bounds := true
	if relay.has_method("reject_overwide"):
		var refused: bool = relay.call("reject_overwide", mesh, a, importer, 0)
		var intact: bool = a.get_active_material(0) == override and b.get_active_material(0) == base \
			and importer.get_mesh() == before and importer.get_surface_material(0) == imported and changes[0] == 2
		bounds = refused and intact
		print("SURFACE_MATERIAL_SLOTS_NATIVE refused=", refused, " intact=", intact)
	if gpu:
		await _capture("after-boundary", [Color.GREEN, Color.RED, Color.BLUE])
	relay.call("set_override", a, 0, null)
	var fallback := a.get_surface_override_material(0) == null and a.get_active_material(0) == base \
		and b.get_active_material(0) == base
	if gpu:
		await _capture("fallback", [Color.RED, Color.RED, Color.BLUE])
	relay.call("set_base", mesh, 0, null)
	relay.call("set_importer", importer, 0, null)
	var after := importer.get_mesh()
	if gpu:
		await _capture("previous-import", [default_pixel, default_pixel, Color.BLUE])
		preview.mesh = after
		await _capture("cleared", [default_pixel, default_pixel, default_pixel])
	var cleared := mesh.surface_get_material(0) == null and a.get_active_material(0) == null \
		and b.get_active_material(0) == null and importer.get_surface_material(0) == null
	var rebuilt := after != before and after == importer.get_mesh() and after.get_surface_count() == 2 \
		and before.surface_get_material(0) == imported and after.surface_get_material(0) == null
	var preserved: bool = mesh.get_surface_count() == 2 and mesh.surface_get_arrays(1)[Mesh.ARRAY_VERTEX] == arrays[Mesh.ARRAY_VERTEX] \
		and a.get_active_material(1) == unaffected and b.get_active_material(1) == unaffected \
		and after.surface_get_material(1) == unaffected
	var signaled: bool = changes[0] == 3
	var save_ok := _roundtrip(mesh, after)
	before = null
	base = null
	override = null
	imported = null
	if relay.has_method("settle_managed_references"):
		relay.call("settle_managed_references")
	var released := false
	for frame in range(8):
		await process_frame
		released = not is_instance_id_valid(ids[0]) and not is_instance_id_valid(ids[1]) and not is_instance_id_valid(ids[2])
		if released:
			break
	var failures := 0 if set_ok and fallback and cleared and rebuilt and preserved and signaled and save_ok and released and bounds and frames_ok else 1
	print("SURFACE_MATERIAL_SLOTS set=", set_ok, " fallback=", fallback, " cleared=", cleared, " rebuilt=", rebuilt,
		" preserved=", preserved, " signaled=", signaled, " saved=", save_ok, " released=", released)
	print("SURFACE_MATERIAL_SLOTS_RESULT failures=", failures)
	if gpu:
		viewport.get_parent().free()
	else:
		a.free()
		b.free()
	relay.free()
	quit(failures)

func _roundtrip(base: ArrayMesh, imported: ArrayMesh) -> bool:
	for extension in ["tres", "res"]:
		for slot in [base, imported]:
			var address: String = "user://surface-material-probe." + extension
			if ResourceSaver.save(slot, address) != OK:
				return false
			var copy := ResourceLoader.load(address, "", ResourceLoader.CACHE_MODE_IGNORE) as ArrayMesh
			DirAccess.remove_absolute(address)
			if copy == null or copy.get_surface_count() != 2 or copy.surface_get_material(0) != null \
					or copy.surface_get_material(1) == null:
				return false
	return true


func _surface_vertices(y: float) -> PackedVector3Array:
	var top_left := Vector3(-0.65, y + 0.4, 0)
	var top_right := Vector3(0.65, y + 0.4, 0)
	var bottom_left := Vector3(-0.65, y - 0.4, 0)
	var bottom_right := Vector3(0.65, y - 0.4, 0)
	return PackedVector3Array([top_left, top_right, bottom_left, top_right, bottom_right, bottom_left])

func _color(material: StandardMaterial3D, value: Color) -> void:
	material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	material.albedo_color = value

func _prepare_viewport(a: MeshInstance3D, b: MeshInstance3D, importer: ImporterMesh) -> void:
	viewport = SubViewport.new()
	viewport.size = Vector2i(480, 240)
	viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	viewport.own_world_3d = true
	var display := TextureRect.new()
	display.texture = viewport.get_texture()
	root.add_child(display)
	display.add_child(viewport)
	var camera := Camera3D.new()
	camera.projection = Camera3D.PROJECTION_ORTHOGONAL
	camera.size = 4.0
	camera.position.z = 5.0
	var lighting := Environment.new()
	lighting.background_mode = Environment.BG_COLOR
	lighting.background_color = BACKGROUND
	lighting.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	lighting.ambient_light_color = Color.WHITE
	lighting.ambient_light_energy = 1.0
	camera.environment = lighting
	viewport.add_child(camera)
	camera.make_current()
	preview = MeshInstance3D.new()
	preview.mesh = importer.get_mesh()
	a.position.x = -2.4
	preview.position.x = 2.4
	for instance in [a, b, preview]:
		viewport.add_child(instance)

func _capture(step: String, expected: Array[Color]) -> void:
	for frame in range(5):
		await process_frame
		await RenderingServer.frame_post_draw
	var pixels := viewport.get_texture().get_image()
	if not _frame_fits(pixels):
		frames_ok = false
		return
	pixels.convert(Image.FORMAT_RGBA8)
	var top: Array[Color] = []
	var bottom: Array[Color] = []
	for x in COLUMNS:
		top.append(pixels.get_pixel(x, TOP))
		bottom.append(pixels.get_pixel(x, BOTTOM))
	var matches := pixels.get_pixel(0, 0) == BACKGROUND
	if expected.is_empty():
		default_pixel = top[0]
		matches = matches and default_pixel != BACKGROUND \
			and top == [default_pixel, default_pixel, default_pixel] and bottom == top
	else:
		matches = matches and top == expected and bottom == [Color.YELLOW, Color.YELLOW, Color.YELLOW]
	var path := OS.get_environment("GODOT_KOTLIN_SHOT_DIR").path_join(step + ".png")
	matches = (pixels.save_png(path) == OK) and matches
	frames_ok = frames_ok and matches
	var digest := HashingContext.new()
	digest.start(HashingContext.HASH_SHA256)
	digest.update(pixels.get_data())
	print("SURFACE_MATERIAL_GPU step=", step, " matches=", matches, " sha256=", digest.finish().hex_encode())
	if not matches:
		print("SURFACE_MATERIAL_GPU_SAMPLES ", top, " ", bottom, " background=", pixels.get_pixel(0, 0))


static func _frame_fits(image: Image) -> bool:
	return image != null and not image.is_empty() and image.get_size() == Vector2i(480, 240)
