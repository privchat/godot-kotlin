extends Node

# P5-344 (matrix 1.15) — the custom Mesh/Texture2D virtuals that no earlier probe reached, each driven by an engine
# caller of its own and read on both channels (GDScript calling the public wrapper, Kotlin calling the generated
# wrapper for the same wrapper). Five families:
#  * AABB: `Mesh._get_aabb` through `Mesh.get_aabb` (scene/resources/mesh.cpp:284-288) and through
#    `MeshInstance3D.get_aabb` (scene/3d/mesh_instance_3d.cpp:239-241).
#  * The triangle-mesh chain: `_surface_get_array_len`/`_surface_get_array_index_len`/`_surface_get_format`/
#    `_surface_get_primitive_type`/`_surface_get_arrays` through `Mesh.get_faces` (mesh.cpp:524-530 + :290-408) and
#    `Mesh.create_trimesh_shape` (mesh.cpp:580-600), and the engine's own cache of the result.
#  * Materials: `_surface_set_material`/`_surface_get_material` through `Mesh.surface_set_material`/
#    `surface_get_material` (mesh.cpp:258-266), including an out-of-range index the engine forwards blindly and the
#    fixture refuses by its own policy.
#  * Blend shapes: `_get_blend_shape_name` through `MeshInstance3D.find_blend_shape_by_name`
#    (mesh_instance_3d.cpp:159-169) and through `ImporterMesh.from_mesh` (scene/resources/3d/importer_mesh.cpp:919-941).
#  * Texture2D: `_get_format`/`_get_image`/`_has_mipmaps`/`_get_mipmap_count` through their public getters
#    (scene/resources/texture.cpp:37-59), `_draw` through `CanvasItem.draw_texture` (canvas_item.cpp:977-983 +
#    texture.cpp:88-93), and `_draw_rect_region` through `CanvasItem.draw_texture_rect_region`
#    (scene/main/canvas_item.cpp:994-999) from a Kotlin `_draw` host and through `TextureRect`'s
#    STRETCH_KEEP_ASPECT_COVERED branch (scene/gui/texture_rect.cpp:84-101), where the engine derives the source rect.
#    Together with P5-139's `_get_width`/`_get_height`/`_has_alpha`/`_is_pixel_opaque`/`_draw_rect` this answers every
#    virtual the pinned dump lists on Texture2D.
# Renamed fixtures for both classes answer none of it, and the same calls then show the documented fallbacks —
# empty AABB, 0 faces, no stored material, -1 blend index, FORMAT_MAX (49), null image, no mipmaps. Every refusal is a
# silent answer, so this scene is gated on zero engine ERROR lines. Two members of the family are refused by name in
# the last cell instead of being driven: `Mesh._set_blend_shape_name` (the dump binds the virtual but no public setter
# on Mesh) and `VisualInstance3D._get_aabb` (the base is abstract, so a script subclass never reaches it).

var failures := 0
var store = null

func _ready() -> void:
	var store_script := load("res://scripts/mesh_texture_store.kt")
	_check(store_script != null, "setup", "mesh_texture_store.kt did not load")
	if store_script == null:
		print("MESH_TEXTURE_VIRTUALS_RESULT failures=", failures)
		preload("res://scene/probe_result.gd").finish(get_tree(), "mesh_texture_virtuals_probe", failures)
		return
	store = Node2D.new()
	store.set_script(store_script)
	add_child(store)
	await _mesh_family()
	await _texture_family()
	_named_refusals()
	print("MESH_TEXTURE_VIRTUALS_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "mesh_texture_virtuals_probe", failures)

func _check(condition: bool, cell: String, detail: String) -> void:
	if not condition:
		failures += 1
		print("MESH_TEXTURE_VIRTUALS_FAIL ", cell, " ", detail)

func _value(text: String, key: String) -> int:
	# Whole-token match, key including the '=': "index_len=" must not answer a query for "len=".
	for token in text.split(" "):
		if token.begins_with(key):
			return int(token.substr(key.length()))
	return -999

func _token(text: String, key: String) -> String:
	for token in text.split(" "):
		if token.begins_with(key):
			return token.substr(key.length())
	return ""

func _box(box: AABB) -> String:
	return "%d_%d_%d_%d_%d_%d" % [int(box.position.x), int(box.position.y), int(box.position.z),
		int(box.size.x), int(box.size.y), int(box.size.z)]

func _points(faces) -> String:
	var text = ""
	for face in faces:
		if text != "":
			text += ";"
		text += "%d_%d_%d" % [int(face.x), int(face.y), int(face.z)]
	return text

func _id(object) -> int:
	return -1 if object == null else object.get_instance_id()

# GDScript's channel over the same public wrappers mesh_texture_store.kt calls from Kotlin.
func _mesh_tokens(mesh, holder, material) -> String:
	var faces = mesh.get_faces()
	var triangle = mesh.generate_triangle_mesh()
	var shape = mesh.create_trimesh_shape()
	mesh.surface_set_material(0, material)
	var stored = mesh.surface_get_material(0)
	mesh.surface_set_material(7, material)
	var kept = mesh.surface_get_material(0)
	var outside = mesh.surface_get_material(3)
	return ("aabb=%s surfaces=%d faces=%d faces_pts=%s tm=%s shape=%d stored=%d kept=%d outside=%d blend=%d "
			+ "missing=%d blends=%d mi_aabb=%s") % [
			_box(mesh.get_aabb()), mesh.get_surface_count(), faces.size(), _points(faces), triangle != null,
			-1 if shape == null else shape.get_faces().size(), _id(stored), _id(kept), _id(outside),
			holder.find_blend_shape_by_name(&"breath"), holder.find_blend_shape_by_name(&"nope"),
			holder.get_blend_shape_count(), _box(holder.get_aabb())]

func _mesh_family() -> void:
	var mesh = load("res://scripts/kotlin_custom_mesh.kt").new()
	var mesh_unbound = load("res://scripts/kotlin_custom_mesh_unbound.kt").new()
	var material := StandardMaterial3D.new()
	var holder := MeshInstance3D.new()
	holder.mesh = mesh
	add_child(holder)
	var holder_unbound := MeshInstance3D.new()
	holder_unbound.mesh = mesh_unbound
	add_child(holder_unbound)

	var engine := _mesh_tokens(mesh, holder, material)
	var kotlin := str(store.call("mesh_channel", mesh.get_instance_id(), material.get_instance_id(),
		holder.get_instance_id()))
	var tables := str(mesh.call("kotlin_mesh_tables"))
	var state := str(mesh.call("kotlin_mesh_state"))
	# The face order is derived from the fixture's own vertex and index tables, not restated here: the engine rebuilt
	# the list from _surface_get_arrays plus the length/format virtuals, indices included.
	var verts = _token(tables, "vertices=").split(",")
	var idx = _token(tables, "indices=").split(",")
	var expected_pts = ""
	for k in idx.size():
		if k > 0:
			expected_pts += ";"
		expected_pts += verts[int(idx[k])]
	print("MESH_TEXTURE_VIRTUALS mesh_engine=", engine)
	print("MESH_TEXTURE_VIRTUALS mesh_kotlin=", kotlin)
	print("MESH_TEXTURE_VIRTUALS mesh_state=", state, " tables=", tables)
	_check(engine == kotlin, "mesh_channel", "the two channels disagreed: gd=%s kotlin=%s" % [engine, kotlin])
	_check(_token(engine, "faces_pts=") == expected_pts, "mesh_faces",
		"the engine did not rebuild the faces from the Kotlin tables: got=%s expected=%s tables=%s"
		 % [_token(engine, "faces_pts="), expected_pts, tables])
	# The shape holds three points per face, the faces come from the index list, and the material is the same object
	# the fixture was handed.
	_check(_value(engine, "surfaces=") == 1 and _value(engine, "faces=") == 6
		and _value(engine, "shape=") == _value(engine, "faces=") * 3,
		"mesh", "the indexed surface did not answer 1 surface / 6 faces / 18 shape points: %s" % engine)
	_check(_token(engine, "aabb=") == "-1_-2_-3_2_4_6" and _token(engine, "mi_aabb=") == "-1_-2_-3_2_4_6",
		"mesh_aabb", "_get_aabb did not reach both AABB callers: %s" % engine)
	_check(_token(engine, "tm=") == "true", "mesh", "generate_triangle_mesh refused the Kotlin surface data: %s" % engine)
	_check(_value(engine, "stored=") == material.get_instance_id()
		and _value(engine, "kept=") == material.get_instance_id() and _value(engine, "outside=") == -1,
		"mesh_material", "surface_set_material/surface_get_material lost the material or accepted index 3: %s" % engine)
	_check(_value(engine, "blend=") == 0 and _value(engine, "missing=") == -1 and _value(engine, "blends=") == 1,
		"mesh_blend", "find_blend_shape_by_name did not enumerate the Kotlin name: %s" % engine)
	for asked in ["aabb=", "len=", "index_len=", "format=", "type=", "arrays=", "blend_count=", "names=", "sets=",
		"reads="]:
		_check(_value(state, asked) > 0, "mesh_dispatch", "%s never moved: %s" % [asked, state])
	_check(_value(state, "refused_sets=") >= 1, "mesh_refusal",
		"the fixture did not refuse the index the engine forwarded: %s" % state)

	# Second engine caller for the blend-shape name, the lod dictionary and the blend-shape arrays.
	var importer := ImporterMesh.from_mesh(mesh)
	var importer_gd := "importer_surfaces=%d importer_blends=%d importer_name=%s" % [importer.get_surface_count(),
		importer.get_blend_shape_count(), importer.get_blend_shape_name(0)]
	var importer_kotlin := str(store.call("mesh_via_importer", mesh.get_instance_id()))
	print("MESH_TEXTURE_VIRTUALS importer_gd=", importer_gd, " importer_kotlin=", importer_kotlin)
	_check(importer_gd == importer_kotlin, "mesh_importer",
		"the two channels disagreed through ImporterMesh: gd=%s kotlin=%s" % [importer_gd, importer_kotlin])
	_check(_value(importer_gd, "importer_blends=") == 1 and _token(importer_gd, "importer_name=") == "breath",
		"mesh_importer", "ImporterMesh.from_mesh lost the Kotlin blend shape: %s" % importer_gd)

	# The engine caches the triangle mesh it built: a second face read asks the AABB virtual again but not the
	# surface ones any more.
	var before := str(mesh.call("kotlin_mesh_state"))
	var faces_again = mesh.get_faces()
	mesh.generate_triangle_mesh()
	var after := str(mesh.call("kotlin_mesh_state"))
	var aabb_before := _value(before, "aabb=")
	mesh.get_aabb()
	var aabb_after := _value(str(mesh.call("kotlin_mesh_state")), "aabb=")
	print("MESH_TEXTURE_VIRTUALS cache faces_again=", faces_again.size(), " before=", before, " after=", after)
	_check(faces_again.size() == 6, "mesh_cache", "the cached face list changed: %d" % faces_again.size())
	for frozen in ["len=", "index_len=", "format=", "type=", "arrays="]:
		_check(_value(after, frozen) == _value(before, frozen), "mesh_cache",
			"%s moved after the engine cached the triangle mesh: before=%s after=%s" % [frozen, before, after])
	_check(aabb_after == aabb_before + 1, "mesh_aabb_live",
		"get_aabb is not asked per call: %d then %d" % [aabb_before, aabb_after])

	# Renamed fixture: the engine answers its own fallbacks on the same calls.
	var unbound_engine := _mesh_tokens(mesh_unbound, holder_unbound, material)
	var unbound_kotlin := str(store.call("mesh_channel", mesh_unbound.get_instance_id(), material.get_instance_id(),
		holder_unbound.get_instance_id()))
	var unbound_state := str(mesh_unbound.call("kotlin_mesh_state"))
	print("MESH_TEXTURE_VIRTUALS unbound_engine=", unbound_engine)
	print("MESH_TEXTURE_VIRTUALS unbound_kotlin=", unbound_kotlin, " unbound_state=", unbound_state)
	_check(unbound_engine == unbound_kotlin, "mesh_unbound",
		"the two channels disagreed on the fallbacks: gd=%s kotlin=%s" % [unbound_engine, unbound_kotlin])
	_check(_token(unbound_engine, "aabb=") == "0_0_0_0_0_0" and _value(unbound_engine, "faces=") == 0
		and _value(unbound_engine, "shape=") == -1 and _token(unbound_engine, "tm=") == "false",
		"mesh_unbound", "the renamed virtuals did not fall back to an empty mesh: %s" % unbound_engine)
	_check(_value(unbound_engine, "stored=") == -1 and _value(unbound_engine, "kept=") == -1, "mesh_unbound",
		"a renamed _surface_set_material still stored something: %s" % unbound_engine)
	_check(_value(unbound_engine, "blend=") == -1 and _value(unbound_engine, "blends=") == 1, "mesh_unbound",
		"a renamed _get_blend_shape_name still matched the requested name: %s" % unbound_engine)
	for untouched in ["aabb=", "len=", "index_len=", "names=", "sets="]:
		_check(_value(unbound_state, untouched) == 0, "mesh_unbound",
			"%s moved on the renamed fixture: %s" % [untouched, unbound_state])

	importer.free()
	holder.free()
	holder_unbound.free()
	mesh.unref()
	mesh_unbound.unref()
	material.unref()

func _texture_family() -> void:
	var tex = load("res://scripts/kotlin_custom_texture.kt").new()
	var tex_unbound = load("res://scripts/kotlin_custom_texture_unbound.kt").new()

	var gd := _texture_tokens(tex)
	var kotlin := str(store.call("texture_channel", tex.get_instance_id()))
	print("MESH_TEXTURE_VIRTUALS texture_gd=", gd, " texture_kotlin=", kotlin)
	_check(gd == kotlin, "texture_channel", "the two channels disagreed: gd=%s kotlin=%s" % [gd, kotlin])
	_check(gd == "w=16 h=8 fmt=5 mips=true count=3 image=4x2/5", "texture_getters",
		"the answered texture did not return its own data: %s" % gd)
	var state := str(tex.call("kotlin_state"))
	for asked in ["width=", "height=", "format=", "image=", "flag=", "count="]:
		_check(_value(state, asked) > 0, "texture_dispatch", "%s never moved: %s" % [asked, state])

	# Draw entry 1: a Kotlin CanvasItem whose _draw calls the engine's own draw_texture_rect_region.
	var host := Node2D.new()
	host.set_script(load("res://scripts/kotlin_custom_draw_host.kt"))
	add_child(host)
	host.call("arm", tex.get_instance_id())
	for frame in 3:
		await get_tree().process_frame
	var host_state := str(host.call("kotlin_state"))
	var drawn := str(tex.call("kotlin_state"))
	print("MESH_TEXTURE_VIRTUALS region_host=", host_state, " texture=", drawn)
	_check(_value(host_state, "draws=") == 1, "texture_draw_host", "the host never drew: %s" % host_state)
	_check(_value(drawn, "region_draws=") == 1 and _token(drawn, "rect=") == "12x6"
		and _token(drawn, "src=") == "1_2_4x3" and _token(drawn, "alpha=") == "0.75"
		and _token(drawn, "transpose=") == "false" and _token(drawn, "clip=") == "true"
		and _token(drawn, "canvas=") == "true",
		"texture_draw_host", "draw_texture_rect_region did not reach _draw_rect_region intact: %s" % drawn)
	_check(_value(drawn, "plain=") == 1 and _token(drawn, "plain_pos=") == "3_4"
		and _token(drawn, "plain_alpha=") == "0.5" and _token(drawn, "plain_transpose=") == "false"
		and _token(drawn, "plain_canvas=") == "true",
		"texture_draw_host", "draw_texture did not reach _draw intact: %s" % drawn)

	# Draw entry 2: the widget route, where the engine derives the source rect from the texture size. A 32x8 control
	# over a 16x8 texture scales by 2, so the derived rect is exactly (0,2) size 16x4.
	var rect_node := TextureRect.new()
	rect_node.texture = tex
	rect_node.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	add_child(rect_node)
	await get_tree().process_frame
	var minimum := rect_node.get_combined_minimum_size()
	rect_node.size = Vector2(32, 8)
	rect_node.queue_redraw()
	for frame in 3:
		await get_tree().process_frame
	var covered := str(tex.call("kotlin_state"))
	print("MESH_TEXTURE_VIRTUALS texture_rect=", covered, " minimum=", minimum)
	_check(minimum == Vector2(16, 8), "texture_rect", "the Kotlin texture did not size the widget: %s" % str(minimum))
	_check(_value(covered, "region_draws=") == 2 and _token(covered, "rect=") == "32x8"
		and _token(covered, "src=") == "0_2_16x4", "texture_rect",
		"TextureRect's covered-aspect branch did not take the region path: %s" % covered)
	# The widget route only ever calls the region entry, so the plain count still belongs to the host alone.
	_check(_value(covered, "plain=") == 1, "texture_rect",
		"TextureRect also reached _draw, which the covered branch does not call: %s" % covered)

	# Renamed texture: the four getters fall back and the fixture is never asked.
	var unbound_gd := _texture_tokens(tex_unbound)
	var unbound_kotlin := str(store.call("texture_channel", tex_unbound.get_instance_id()))
	var unbound_state := str(tex_unbound.call("kotlin_state"))
	print("MESH_TEXTURE_VIRTUALS texture_unbound_gd=", unbound_gd, " kotlin=", unbound_kotlin,
		" state=", unbound_state)
	_check(unbound_gd == unbound_kotlin, "texture_unbound",
		"the two channels disagreed on the fallbacks: gd=%s kotlin=%s" % [unbound_gd, unbound_kotlin])
	_check(unbound_gd == "w=0 h=0 fmt=49 mips=false count=0 image=null", "texture_unbound",
		"the renamed texture did not answer FORMAT_MAX/null/false/0: %s" % unbound_gd)
	for untouched in ["image=", "flag=", "count=", "unused="]:
		_check(_value(unbound_state, untouched) == 0, "texture_unbound",
			"%s moved on the renamed fixture: %s" % [untouched, unbound_state])

	host.free()
	rect_node.free()
	tex.unref()
	tex_unbound.unref()

func _texture_tokens(tex) -> String:
	var image = tex.get_image()
	return "w=%d h=%d fmt=%d mips=%s count=%d image=%s" % [tex.get_width(), tex.get_height(), tex.get_format(),
		tex.has_mipmaps(), tex.get_mipmap_count(),
		"null" if image == null else "%dx%d/%d" % [image.get_width(), image.get_height(), image.get_format()]]

# Two members of the family stay refused by name, and the engine says so itself.
func _named_refusals() -> void:
	var setter_bound := ClassDB.class_has_method("Mesh", "set_blend_shape_name", false)
	var virtual_in_dump := ClassDB.class_has_method("Mesh", "_set_blend_shape_name", false)
	var visual_instantiable := ClassDB.can_instantiate("VisualInstance3D")
	var mesh_instance_is_visual := ClassDB.is_parent_class("MeshInstance3D", "VisualInstance3D")
	print("MESH_TEXTURE_VIRTUALS refusals setter=", setter_bound, " virtual=", virtual_in_dump,
		" visual_instantiable=", visual_instantiable, " visual_parent=", mesh_instance_is_visual)
	# `Mesh._set_blend_shape_name` is bound as a virtual but Mesh binds no public setter, so no script call reaches it;
	# every concrete subclass (ArrayMesh, ImmediateMesh, PrimitiveMesh) overrides the C++ setter instead.
	_check(not setter_bound, "refusal_setter",
		"Mesh does bind a public set_blend_shape_name, so _set_blend_shape_name is reachable after all")
	_check(virtual_in_dump, "refusal_virtual",
		"the dump no longer lists _set_blend_shape_name on Mesh, so the census entry this cell refuses has moved")
	# `VisualInstance3D._get_aabb` cannot be reached from a script class: the base is registered virtual-only
	# (scene/register_scene_types.cpp:648) and each concrete subclass overrides get_aabb in C++.
	_check(not visual_instantiable and mesh_instance_is_visual, "refusal_visual_aabb",
		"VisualInstance3D is script-instantiable after all, so _get_aabb on the base is reachable: %s/%s"
		 % [str(visual_instantiable), str(mesh_instance_is_visual)])
