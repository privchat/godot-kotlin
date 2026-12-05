@tool
extends EditorPlugin

const SCRIPT := "@SCRIPT@"
const MANIFEST := "res://manifest.r153manifest"
const PAYLOAD := "res://payload.r153payload"
const DEFAULT_MATH := {
	"offset": Vector2(0.25, -0.5),
	"extent": Vector2i(2, 3),
	"direction": Vector3(-1, 0.5, 0.25),
	"anchor": Vector3i(-2147483648, 0, 2147483647),
	"region": Rect2i(1, 2, 3, 4),
	"tint": Color.RED,
}
const COMPOSED_MATH := {
	"offset": Vector2(-0.75, 0.5),
	"extent": Vector2i(4, 7),
	"direction": Vector3(0.5, -0.25, -1),
	"anchor": Vector3i(2147483647, 1, -2147483648),
	"region": Rect2i(-1, 6, 2, 3),
	"tint": Color.LIME,
}
var importer: EditorImportPlugin

func _enter_tree() -> void:
	var script := load(SCRIPT) as Script
	if script != null and script.can_instantiate() and script.is_tool():
		importer = EditorImportPlugin.new()
		importer.set_script(script)
		add_import_plugin(importer)
	run.call_deferred()

func _exit_tree() -> void:
	unregister()

func unregister() -> void:
	if importer != null:
		remove_import_plugin(importer)
		importer = null

func run() -> void:
	var fs := EditorInterface.get_resource_filesystem()
	var deadline := Time.get_ticks_msec() + 16000
	while Time.get_ticks_msec() < deadline:
		await get_tree().process_frame
		if not fs.is_scanning() and config(MANIFEST) != null and config(PAYLOAD) != null:
			break
	if importer == null or config(MANIFEST) == null or config(PAYLOAD) == null:
		print("CSHARP_EDITOR_COMPANION_IMPORT_RESULT failures=1")
		get_tree().quit(1)
		return
	var before: int = importer.call("child_calls")
	var initial := imported_name(PAYLOAD) == "body:initial:1.0" and before == 1 and verify_math(config(PAYLOAD), DEFAULT_MATH)
	var late: bool = importer.call("outside_scope")
	var observed: Array[PackedStringArray] = []
	var collect := func(paths: PackedStringArray): observed.append(paths)
	fs.resources_reimported.connect(collect)
	write_manifest("compose")
	fs.reimport_files(PackedStringArray([MANIFEST]))
	var native_signals: bool = observed == [PackedStringArray([PAYLOAD]), PackedStringArray([MANIFEST])]
	var composed: bool = importer.call("composed") and importer.call("child_calls") == before + 1
	var language_control: bool = not importer.has_method("legacy_limit") or importer.call("legacy_limit")
	print("COMPANION_KOTLIN_LEGACY_LIMIT=", importer.has_method("legacy_limit") and language_control)
	var saved := config(PAYLOAD)
	var artifact_path: String = saved.get_value("remap", "path", "") if saved != null else ""
	var metadata: bool = verify_metadata(saved) and verify_math(saved, COMPOSED_MATH)
	var artifact: bool = not artifact_path.is_empty() and imported_name(PAYLOAD) == "body:配套:2.5" \
		and imported_name(MANIFEST) == "compose"
	var before_child := FileAccess.get_file_as_bytes(PAYLOAD + ".import")
	var before_artifact := FileAccess.get_file_as_bytes(artifact_path) if not artifact_path.is_empty() else PackedByteArray()
	observed.clear()
	write_manifest("reject")
	fs.reimport_files(PackedStringArray([MANIFEST]))
	var quiet_rejection: bool = observed == [PackedStringArray([MANIFEST])] and importer.call("refused") \
		and importer.call("child_calls") == before + 1 and not before_artifact.is_empty() \
		and FileAccess.get_file_as_bytes(PAYLOAD + ".import") == before_child \
		and FileAccess.get_file_as_bytes(artifact_path) == before_artifact \
		and imported_name(MANIFEST) == "reject"
	fs.resources_reimported.disconnect(collect)
	var reference := weakref(importer)
	unregister()
	var cleanup := await release_ref(reference)
	cleanup = await settle_scan(fs) and cleanup
	var reloaded_config := config(PAYLOAD)
	var reload := verify_metadata(reloaded_config) and verify_math(reloaded_config, COMPOSED_MATH) and imported_name(PAYLOAD) == "body:配套:2.5"
	var passed := initial and late and native_signals and composed and language_control and metadata and artifact \
		and quiet_rejection and cleanup and reload
	print("CSHARP_EDITOR_COMPANION_IMPORT_SHARED initial=", initial, " late=", late, " signals=", native_signals,
		" composed=", composed, " metadata=", metadata, " artifact=", artifact, " rejected=", quiet_rejection,
		" cleanup=", cleanup, " reload=", reload)
	print("CSHARP_EDITOR_COMPANION_IMPORT_RESULT failures=", 0 if passed else 1)
	get_tree().quit(0 if passed else 1)

func settle_scan(filesystem: EditorFileSystem) -> bool:
	# The source edits and importer removal can queue work after reimport_files returns.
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

func config(path: String) -> ConfigFile:
	var result := ConfigFile.new()
	return result if result.load(path + ".import") == OK else null

func imported_name(path: String) -> String:
	var resource := ResourceLoader.load(path, "Resource", ResourceLoader.CACHE_MODE_IGNORE)
	return resource.resource_name if resource != null else ""

func verify_math(cfg: ConfigFile, expected: Dictionary) -> bool:
	if cfg == null:
		return false
	for key in expected:
		var value: Variant = cfg.get_value("params", key, null)
		if typeof(value) != typeof(expected[key]) or value != expected[key]:
			return false
	return true

func verify_metadata(cfg: ConfigFile) -> bool:
	if cfg == null or typeof(cfg.get_value("params", "caption", null)) != TYPE_STRING_NAME \
			or cfg.get_value("params", "caption") != &"配套" or cfg.get_value("params", "weight", null) != 2.5:
		return false
	var metadata: Variant = cfg.get_value("remap", "generator_parameters", null)
	if typeof(metadata) != TYPE_DICTIONARY or metadata.get_typed_key_builtin() != TYPE_STRING_NAME:
		return false
	var row: Variant = metadata.get(&"source")
	return typeof(row) == TYPE_DICTIONARY and row.get_typed_key_builtin() == TYPE_STRING_NAME \
		and typeof(row.get(&"origin")) == TYPE_NODE_PATH and row.get(&"origin") == ^"Root/Payload" \
		and typeof(row.get(&"revision")) == TYPE_INT and row.get(&"revision") == 9007199254740993

func write_manifest(body: String) -> void:
	var file := FileAccess.open(MANIFEST, FileAccess.WRITE)
	file.store_string(body + "\n")
	file.close()

func release_ref(reference: WeakRef) -> bool:
	for i in range(20):
		if reference.get_ref() == null:
			return true
		if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
			var collector := Node.new()
			collector.set_script(load("res://scripts/BuildProfileLifetime.cs"))
			collector.call("CollectWrappers")
			collector.free()
		await get_tree().process_frame
	return reference.get_ref() == null
