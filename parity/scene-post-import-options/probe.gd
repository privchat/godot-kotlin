@tool
extends EditorPlugin

const VALID := "res://post-valid.gltf"
const DUPLICATE := "res://post-duplicate.gltf"
const WIDE := "res://post-wide.gltf"
const OVERFLOW := "res://post-overflow.gltf"
const INPUTS := [VALID, DUPLICATE, WIDE, OVERFLOW]
const MODE := "rpost/layout"
const ACTIVE := "rpost/enabled"
const DEFAULT_MATH := {
	"offset": Vector2(0.25, -0.5),
	"extent": Vector2i(2, 3),
	"direction": Vector3(-1, 0.5, 0.25),
	"anchor": Vector3i(-2147483648, 0, 2147483647),
	"region": Rect2i(1, 2, 3, 4),
	"tint": Color.RED,
}
const EDITED_MATH := {
	"offset": Vector2(-0.75, 0.5),
	"extent": Vector2i(4, 7),
	"direction": Vector3(0.5, -0.25, -1),
	"anchor": Vector3i(2147483647, 1, -2147483648),
	"region": Rect2i(-1, 6, 2, 3),
	"tint": Color.LIME,
}

func _enter_tree() -> void:
	verify.call_deferred()

func frames(count: int) -> void:
	for frame in count:
		await get_tree().process_frame

func params(source: String) -> ConfigFile:
	var config := ConfigFile.new()
	return config if config.load(source + ".import") == OK else null

func options_absent(source: String) -> bool:
	var config := params(source)
	if config == null or config.has_section_key("params", MODE) or config.has_section_key("params", ACTIVE):
		return false
	for key in DEFAULT_MATH:
		if config.has_section_key("params", "rpost/" + key):
			return false
	return true

func math_params(config: ConfigFile, expected: Dictionary) -> bool:
	if config == null:
		return false
	for key in expected:
		var value: Variant = config.get_value("params", "rpost/" + key, null)
		if typeof(value) != typeof(expected[key]) or value != expected[key]:
			return false
	return true

func artifact(source: String, expected_layout: int, expected_enabled: bool, with_metadata: bool, expected_math: Dictionary = {}) -> bool:
	var packed := ResourceLoader.load(source, "PackedScene", ResourceLoader.CACHE_MODE_IGNORE) as PackedScene
	if packed == null:
		return false
	var root := packed.instantiate()
	var child := root.get_node_or_null("MeshNode")
	var valid := child is MeshInstance3D and child.owner == root
	if with_metadata:
		valid = valid and root.has_meta(&"schema_layout") and root.has_meta(&"schema_enabled")
		if valid:
			var layout: Variant = root.get_meta(&"schema_layout")
			var enabled: Variant = root.get_meta(&"schema_enabled")
			valid = typeof(layout) == TYPE_INT and layout == expected_layout and typeof(enabled) == TYPE_BOOL and enabled == expected_enabled
	else:
		valid = valid and not root.has_meta(&"schema_layout") and not root.has_meta(&"schema_enabled")
	for key in DEFAULT_MATH:
		if with_metadata:
			var meta := StringName("schema_" + key)
			var value: Variant = root.get_meta(meta) if root.has_meta(meta) else null
			valid = valid and expected_math.has(key) and typeof(value) == typeof(expected_math[key]) and value == expected_math[key]
		else:
			valid = valid and not root.has_meta("schema_" + key)
	root.free()
	return valid

func verify() -> void:
	var filesystem := EditorInterface.get_resource_filesystem()
	for frame in 300:
		if not filesystem.is_scanning() and FileAccess.file_exists(OVERFLOW + ".import"):
			break
		await get_tree().process_frame

	var baseline := options_absent(VALID) and artifact(VALID, 0, true, false)
	var script := load("@SCRIPT@") as Script
	if script == null or not script.can_instantiate():
		print("CSHARP_SCENE_POST_IMPORT_OPTIONS script_unavailable")
		get_tree().quit(1)
		return
	var extension := EditorScenePostImportPlugin.new()
	extension.set_script(script)
	var weak := weakref(extension)
	add_scene_post_import_plugin(extension)
	filesystem.reimport_files(PackedStringArray(INPUTS))
	await frames(8)

	var config := params(VALID)
	var defaults: bool = config != null and config.get_value("params", MODE, null) == 0 and config.get_value("params", ACTIVE, null) == true
	defaults = defaults and math_params(config, DEFAULT_MATH) and artifact(VALID, 0, true, true, DEFAULT_MATH)
	var duplicate := options_absent(DUPLICATE) and artifact(DUPLICATE, 0, true, false)
	var wide := options_absent(WIDE) and artifact(WIDE, 0, true, false)
	var overflow := options_absent(OVERFLOW) and artifact(OVERFLOW, 0, true, false)
	var edited := false
	if config != null:
		config.set_value("params", MODE, 1)
		config.set_value("params", ACTIVE, false)
		for key in EDITED_MATH:
			config.set_value("params", "rpost/" + key, EDITED_MATH[key])
		if config.save(VALID + ".import") == OK:
			filesystem.reimport_files(PackedStringArray([VALID]))
			await frames(8)
			var saved := params(VALID)
			edited = saved != null and saved.get_value("params", MODE, null) == 1 and saved.get_value("params", ACTIVE, null) == false
			edited = edited and math_params(saved, EDITED_MATH) and artifact(VALID, 1, false, true, EDITED_MATH)

	remove_scene_post_import_plugin(extension)
	extension = null
	await frames(12)
	if weak.get_ref() != null and ResourceLoader.exists("res://scripts/MixerPostProcessGc.cs"):
		var collector: RefCounted = load("res://scripts/MixerPostProcessGc.cs").new()
		collector.call("collect_wrappers")
		await frames(12)
	var released := weak.get_ref() == null
	filesystem.reimport_files(PackedStringArray([VALID]))
	await frames(8)
	var removed := options_absent(VALID) and artifact(VALID, 0, true, false)
	var passed := baseline and defaults and duplicate and wide and overflow and edited and released and removed
	print("SCENE_POST_IMPORT_MATH defaults=", defaults, " edited=", edited, " overflow_atomic=", overflow, " unregistered=", removed)
	print("CSHARP_SCENE_POST_IMPORT_OPTIONS baseline=", baseline, " defaults=", defaults, " duplicate=", duplicate,
		" wide=", wide, " edited=", edited, " released=", released, " removed=", removed)
	get_tree().quit(0 if passed else 1)
