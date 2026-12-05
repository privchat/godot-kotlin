@tool
extends EditorPlugin

const SCRIPT := "@SCRIPT@"
const SCENE_SCRIPT := "res://scripts/kotlin_scene_vector_refusal.kt"
const SOURCE := "res://tiles.r190crop"
const SCENE := "res://scene.r190scene"
const PARK := "res://park.svg"
const EXTENT := &"crop_extent"
const DEFAULT_MATH := {
	"offset": Vector2(0.25, -0.5), "direction": Vector3(-1, 0.5, 0.25),
	"anchor": Vector3i(-2147483648, 0, 2147483647), "region": Rect2i(1, 2, 3, 4), "tint": Color.RED,
	"bounds": Rect2(0.25, -0.5, 4, 2),
	"weights": Vector4(-0.5, 0.25, 1, -2),
	"grid": Vector4i(-2147483648, -3, 2, 2147483647),
	"rotation": Quaternion(0, 0, 0, 1),
	"clip_plane": Plane(1, 0, 0, -2.5),
	"volume": AABB(Vector3(1, 2, 3), Vector3(4, 5, 6)),
	"canvas": Transform2D(Vector2(1, 0), Vector2(0, 2), Vector2(3, -4)),
	"axes": Basis(Vector3(1, 0.25, 0), Vector3(0, 2, 0.5), Vector3(0.5, 0, 3)),
	"pose": Transform3D(Vector3(1, 0.25, 0), Vector3(0, 2, 0.5), Vector3(0.5, 0, 3), Vector3(2, -4, 6.25)),
	"frustum": Projection(Vector4(1, 0, 0.25, 0), Vector4(0, 2, 0, 0), Vector4(0, 0, 3, -1), Vector4(0, 0, -2, 1)),
}
const EDITED_MATH := {
	"offset": Vector2(-0.75, 0.5), "direction": Vector3(0.5, -0.25, -1),
	"anchor": Vector3i(2147483647, 1, -2147483648), "region": Rect2i(-1, 6, 2, 3), "tint": Color.LIME,
	"bounds": Rect2(-1.5, 2.25, 3, 7),
	"weights": Vector4(2, -0.25, 0.5, 1),
	"grid": Vector4i(2147483647, 5, -7, -2147483648),
	"rotation": Quaternion(0.5, -0.5, 0.5, 0.5),
	"clip_plane": Plane(0, -1, 0, 1.25),
	"volume": AABB(Vector3(-5, 0.5, -2), Vector3(6, 4, 2)),
	"canvas": Transform2D(Vector2(0, 1), Vector2(-1, 0), Vector2(-2, 2.5)),
	"axes": Basis(Vector3(2, 0, -0.25), Vector3(0.5, 3, 0), Vector3(0, 0.25, 4)),
	"pose": Transform3D(Vector3(2, 0, -0.25), Vector3(0.5, 3, 0), Vector3(0, 0.25, 4), Vector3(-1, 2.5, -4)),
	"frustum": Projection(Vector4(2, 0.5, 0, 0), Vector4(0, 3, -0.25, 0), Vector4(0, 0, 4, -1), Vector4(0, 0, -3, 1)),
}
var importer: EditorImportPlugin
var scene_importer: EditorSceneFormatImporter

func _enter_tree() -> void:
	var script := load(SCRIPT) as Script
	if script != null and script.can_instantiate() and script.is_tool():
		importer = EditorImportPlugin.new()
		importer.set_script(script)
		add_import_plugin(importer)
	if ResourceLoader.exists(SCENE_SCRIPT):
		scene_importer = EditorSceneFormatImporter.new()
		scene_importer.set_script(load(SCENE_SCRIPT))
		add_scene_format_importer_plugin(scene_importer)
	run.call_deferred()

func _exit_tree() -> void:
	unregister()

func unregister() -> void:
	if importer != null:
		remove_import_plugin(importer)
		importer = null
	if scene_importer != null:
		remove_scene_format_importer_plugin(scene_importer)
		scene_importer = null

func run() -> void:
	var filesystem := EditorInterface.get_resource_filesystem()
	var deadline := Time.get_ticks_msec() + 16000
	while Time.get_ticks_msec() < deadline:
		await get_tree().process_frame
		if not filesystem.is_scanning() and config_for(SOURCE) != null and config_for(PARK) != null \
				and (scene_importer == null or config_for(SCENE) != null):
			break
	var cfg := config_for(SOURCE)
	if importer == null or cfg == null:
		result(false)
		return
	var importer_packed := packed_extensions(importer, &"_get_recognized_extensions", "r190crop")
	var importer_typed := not SCRIPT.ends_with(".kt") or packed_metadata(importer.get_script(), &"_get_recognized_extensions")
	print("CSHARP_EDITOR_IMPORT_VECTOR2I_EXTENSIONS packed=", importer_packed)
	if SCRIPT.ends_with(".kt"):
		print("KOTLIN_EDITOR_IMPORT_VECTOR2I_METADATA typed=", importer_typed)
	var stored_default: Variant = cfg.get_value("params", EXTENT)
	var default: bool = stored_default is Vector2i and stored_default == Vector2i(2, 3) and stored_math(cfg, DEFAULT_MATH)
	var first := artifact(Vector2i(2, 3), "initial")
	var path: String = cfg.get_value("remap", "path", "")
	var attempts: int = importer.call(&"import_calls")
	var changed := reimport(filesystem, cfg, Vector2i(4, 5), EDITED_MATH)
	var updated := config_for(SOURCE)
	var vector: bool = changed and updated != null and updated.get_value("remap", "valid", true) \
		and updated.get_value("params", EXTENT) == Vector2i(4, 5) and importer.call(&"last_shape") == "4,5" \
		and importer.call(&"import_calls") == attempts + 1 and stored_math(updated, EDITED_MATH) \
		and artifact(Vector2i(4, 5), "edited", Color.LIME)
	await select(SOURCE)
	var inspector := await has_math_options()
	await select(PARK)

	var prior := FileAccess.get_file_as_bytes(path)
	attempts = importer.call(&"import_calls")
	print("VECTOR2I_EXPECTED_INVALID_BEGIN")
	var saved := reimport(filesystem, cfg, Vector2(5.0, 6.0))
	var invalid := config_for(SOURCE)
	var refused: bool = saved and invalid != null and not invalid.get_value("remap", "valid", true) \
		and importer.call(&"import_calls") == attempts and not prior.is_empty() and FileAccess.get_file_as_bytes(path) == prior
	var bad_math := EDITED_MATH.duplicate()
	bad_math["clip_plane"] = Plane(1, 0, 0, INF)
	var kotlin := SCRIPT.ends_with(".kt")
	var entered: int = importer.call(&"import_entries") if kotlin else -1
	var saved_nonfinite := reimport(filesystem, cfg, Vector2i(4, 5), bad_math)
	print("VECTOR2I_EXPECTED_INVALID_END")
	var nonfinite_cfg := config_for(SOURCE)
	refused = refused and saved_nonfinite and nonfinite_cfg != null \
		and not nonfinite_cfg.get_value("remap", "valid", true) and importer.call(&"import_calls") == attempts \
		and FileAccess.get_file_as_bytes(path) == prior
	if kotlin:
		var refused_before_dispatch: bool = importer.call(&"import_entries") == entered
		var invalid_schema: Array[Dictionary] = importer.call(&"_get_import_options", "res://overflow.r190crop", 0)
		var atomic := invalid_schema.is_empty()
		print("KOTLIN_EDITOR_IMPORT_MATH_REFUSAL before_dispatch=", refused_before_dispatch, " schema_atomic=", atomic)
		refused = refused and refused_before_dispatch and atomic

	var restore := reimport(filesystem, cfg, Vector2i(6, 4), DEFAULT_MATH)
	var restored := config_for(SOURCE)
	var recovered: bool = restore and restored != null and restored.get_value("remap", "valid", true) \
		and restored.get_value("params", EXTENT) == Vector2i(6, 4) and importer.call(&"last_shape") == "6,4" \
		and importer.call(&"import_calls") == attempts + 1 and stored_math(restored, DEFAULT_MATH) \
		and artifact(Vector2i(6, 4), "restored")
	var watched := weakref(importer)
	var distinct_scope := scene_importer != null
	var scene_watch := weakref(scene_importer) if distinct_scope else null
	var scene_atomic := false
	var scene_packed := false
	var scene_typed := false
	if distinct_scope:
		scene_packed = packed_extensions(scene_importer, &"_get_extensions", "r190scene")
		scene_typed = packed_metadata(scene_importer.get_script(), &"_get_extensions")
		var scene_cfg := config_for(SCENE)
		var scene := ResourceLoader.load(SCENE, "PackedScene", ResourceLoader.CACHE_MODE_IGNORE)
		scene_atomic = scene_cfg != null and scene != null and not scene_cfg.has_section_key("params", "sibling") \
			and not scene_cfg.has_section_key("params", EXTENT)
	unregister()
	var cleanup := await released(watched)
	if distinct_scope:
		var scene_cleaned := await released(scene_watch)
		print("KOTLIN_SCENE_IMPORT_MATH_SCHEMA_REFUSAL atomic=", scene_atomic, " cleanup=", scene_cleaned)
		print("KOTLIN_SCENE_VECTOR2I_EXTENSIONS packed=", scene_packed, " typed=", scene_typed)
		cleanup = cleanup and scene_atomic and scene_cleaned
	cleanup = await release_pending_scans(filesystem) and cleanup
	print("CSHARP_EDITOR_IMPORT_VECTOR2I default=", default, " first=", first, " vector=", vector,
		" inspector=", inspector, " refused=", refused, " recovered=", recovered, " cleanup=", cleanup)
	result(default and first and vector and inspector and refused and recovered and cleanup
		and importer_packed and importer_typed and (not distinct_scope or (scene_packed and scene_typed)))

func release_pending_scans(filesystem: EditorFileSystem) -> bool:
	# PNG output and plugin unregistration can queue a scan in the full reference project.
	# Scan explicitly and allow deferred filesystem work to settle before quitting.
	filesystem.scan()
	var idle_frames := 0
	var deadline := Time.get_ticks_msec() + 5000
	while Time.get_ticks_msec() < deadline:
		await get_tree().process_frame
		if filesystem.is_scanning():
			idle_frames = 0
		else:
			idle_frames += 1
			if idle_frames >= 3:
				return true
	return false

func packed_extensions(plugin: Object, method: StringName, expected: String) -> bool:
	var extensions: Variant = plugin.call(method)
	return typeof(extensions) == TYPE_PACKED_STRING_ARRAY and extensions == PackedStringArray([expected])

func packed_metadata(implementation: Script, method: StringName) -> bool:
	for candidate in implementation.get_script_method_list():
		if candidate.name == method:
			return candidate.return.type == TYPE_PACKED_STRING_ARRAY
	return false

func config_for(path: String) -> ConfigFile:
	if not FileAccess.file_exists(path + ".import"):
		return null
	var cfg := ConfigFile.new()
	return cfg if cfg.load(path + ".import") == OK else null

func stored_math(cfg: ConfigFile, values: Dictionary) -> bool:
	for key in values:
		var actual: Variant = cfg.get_value("params", key, null)
		if typeof(actual) != typeof(values[key]) or actual != values[key]:
			return false
	return true

func reimport(filesystem: EditorFileSystem, cfg: ConfigFile, value: Variant, values: Dictionary = EDITED_MATH) -> bool:
	cfg.set_value("params", EXTENT, value)
	for key in values:
		cfg.set_value("params", key, values[key])
	if cfg.save(SOURCE + ".import") != OK:
		return false
	filesystem.reimport_files(PackedStringArray([SOURCE]))
	return true

func artifact(size: Vector2i, phase: String, tint: Color = Color.RED) -> bool:
	var image := ResourceLoader.load(SOURCE, "Image", ResourceLoader.CACHE_MODE_IGNORE) as Image
	return image != null and image.get_size() == size and image.get_pixel(0, 0) == tint \
		and image.get_pixelv(size - Vector2i.ONE) == Color.MAGENTA \
		and image.save_png("res://artifact-" + phase + ".png") == OK

func select(path: String) -> void:
	EditorInterface.get_file_system_dock().navigate_to_path(path)
	var docks := get_tree().root.find_children("*", "ImportDock", true, false)
	if docks.size() == 1:
		docks[0].open()
	for frame in range(8):
		await get_tree().process_frame

func has_math_options() -> bool:
	for dock in get_tree().root.find_children("*", "ImportDock", true, false):
		for inspector in dock.find_children("*", "EditorInspector", true, false):
			var edited: Object = inspector.get_edited_object()
			if edited == null:
				continue
			var expected := EDITED_MATH.duplicate()
			expected["crop_extent"] = Vector2i(4, 5)
			expected["enabled"] = true
			for property in edited.get_property_list():
				var key := String(property.name)
				if expected.has(key) and property.type == typeof(expected[key]) and edited.get(property.name) == expected[key]:
					expected.erase(key)
			if expected.is_empty():
				var live := EditorInterface.get_inspector()
				EditorInterface.inspect_object(edited, "", true)
				for frame in range(8):
					await get_tree().process_frame
				var rows := {
					"crop_extent": &"EditorPropertyVector2i", "offset": &"EditorPropertyVector2",
					"direction": &"EditorPropertyVector3", "anchor": &"EditorPropertyVector3i",
					"region": &"EditorPropertyRect2i", "tint": &"EditorPropertyColor",
					"bounds": &"EditorPropertyRect2",
					"weights": &"EditorPropertyVector4",
					"grid": &"EditorPropertyVector4i",
					"rotation": &"EditorPropertyQuaternion",
					"clip_plane": &"EditorPropertyPlane",
					"volume": &"EditorPropertyAABB",
					"canvas": &"EditorPropertyTransform2D",
					"axes": &"EditorPropertyBasis",
					"pose": &"EditorPropertyTransform3D",
					"frustum": &"EditorPropertyProjection",
				}
				for row in live.find_children("*", "EditorProperty", true, false):
					var key := String(row.get_edited_property())
					if rows.get(key) == row.get_class():
						rows.erase(key)
				EditorInterface.inspect_object(null, "", true)
				return rows.is_empty()
	return false

func released(lease: WeakRef) -> bool:
	for frame in range(20):
		if lease.get_ref() == null:
			return true
		if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
			var collector := Node.new()
			collector.set_script(load("res://scripts/BuildProfileLifetime.cs"))
			collector.call(&"CollectWrappers")
			collector.free()
		await get_tree().process_frame
	return lease.get_ref() == null

func result(passed: bool) -> void:
	print("CSHARP_EDITOR_IMPORT_VECTOR2I_RESULT failures=", 0 if passed else 1)
	get_tree().quit(0 if passed else 1)
