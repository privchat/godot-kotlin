extends Node

# Path-registry acceptance driver (#28) — the file set on disk is the input, the generator's registry is
# the mapping, and nothing here derives a class name from a file name.
#
# What phase1k cannot cover: it hardcodes both paths and both class names, so it passes even if the
# mapping is rebuilt from filenames. This driver enumerates every `.kt` under `res://scripts/`, loads
# each one, and asks the *loaded script* which state its mounted instance carries. The harness
# compares that report with `generatedScriptPaths` in the build's registry. Authored `kotlin_state`
# methods, where present, are also invoked through the engine; a script need not define one.
#
# L-d is the no-fallback clause: a file that exists on disk but is not in the registry (a stale deploy,
# the exact failure mode the spec's build section warns about) must return no resource and be counted as
# `load_unbound`, rather than loading as some other class.
#
# L-e/L-f repeat phase1k's teardown contract: everything created here is released before quitting.
# Quitting with a reference held leaves the last unref to Godot's static-destruction pass, after the
# dylib is gone — measured as `Leaked instance … Reference count: 1` then SIGSEGV in
# `__cxa_finalize_ranges` (see logs/phase1k-verbose-before.log).

const SCRIPT_DIR := "res://scripts"
const STRAY_NAME := "stray_unknown.kt"
const STRAY_PATH := "res://scripts/stray_unknown.kt"
# P1-11: files of ordinary Kotlin that hold no script class (generic helpers beside the scripts). They are compiled
# into the binary and deployed like every source, and the path registry must *not* answer for them.
const HELPER_FILES := ["generic_helpers.kt", "pipeline_log.kt"]

var failures := 0
var loader = null
var nodes := []
var values := []
var scripts := []
var editor_only := []

func _ready() -> void:
	print("PHASE1L_BEGIN godot=", Engine.get_version_info().get("string", "?"))

	# L-a: the loader has to be registered before the engine can see a `.kt` at all.
	loader = KotlinFormatLoader.new()
	_check(loader != null, "L-a", "KotlinFormatLoader.new() failed")
	if loader == null:
		await _cleanup()
		return
	ResourceLoader.add_resource_format_loader(loader)

	# L-b: enumerate the payload the generator was fed. Extension only — the drivers live here too.
	var files := _kt_files()
	print("PHASE1L_FILES=", ",".join(files))
	_check(files.size() >= 1, "L-b", "no .kt found under %s — the script sources were never deployed" % SCRIPT_DIR)
	if files.is_empty():
		await _cleanup()
		return

	# L-c: every file on disk loads, and each loaded script answers with a distinct class of its own.
	var mapping := {}
	for file in files:
		var path: String = SCRIPT_DIR + "/" + file
		if HELPER_FILES.has(file):
			_check(not ResourceLoader.exists(path), "L-c", "the helper-only %s answers as a script resource" % path)
			continue
		_check(ResourceLoader.exists(path), "L-c", "%s is on disk but the engine does not see it" % path)
		var script = ResourceLoader.load(path)
		_check(script != null and is_instance_valid(script), "L-c", "%s loaded as nothing" % path)
		if script == null:
			continue
		_check(script.get_class() == "KotlinScript", "L-c", "%s loaded as %s" % [path, script.get_class()])
		scripts.append(script)

		# P3-2a: a script mounts on its own engine base — a Node one in the tree, any other one held as a value.
		var base: String = script.get_instance_base_type()
		# Non-instantiable editor bases cannot be mounted in this game-mode sweep.
		if ClassDB.class_exists(base) and not ClassDB.can_instantiate(base):
			editor_only.append(file)
			continue
		var node
		if ClassDB.is_parent_class(base, "Node") or base == "Object":
			node = Node2D.new() if base == "Object" else ClassDB.instantiate(base)
			if node != null:
				node.set_script(script)
				add_child(node)
				nodes.append(node)
		else:
			node = script.new()
			if node != null:
				values.append(node)
		_check(is_instance_valid(node), "L-c", "%s could not instantiate its %s base" % [path, base])
		if not is_instance_valid(node):
			continue

		# Authored scripts do not have to implement the probe-specific kotlin_state method.
		# The loader's native registry independently identifies the instance attached to this owner.
		var registered: String = script.instance_state(node.get_instance_id())
		var carries := _value_of(registered, "script=")
		_check(carries != "", "L-c", "%s has no registered class: %s" % [path, registered])
		if carries != "":
			mapping[file] = carries
		if _names(script.get_script_method_list()).has("kotlin_state"):
			_check(node.has_method("kotlin_state"), "L-c", "%s lists kotlin_state but cannot dispatch it" % path)
			if node.has_method("kotlin_state"):
				var state: Variant = node.call("kotlin_state")
				_check(state is String and _value_of(state, "script=") == carries, "L-c",
					"%s authored and registered classes disagree: %s / %s" % [path, state, registered])

	print("PHASE1L_EDITOR_ONLY=", ",".join(editor_only))
	_check(editor_only == ["kotlin_authored_inspector.kt", "kotlin_authored_inspector_row.kt", "kotlin_breakpoint_panel.kt", "kotlin_context_menu.kt", "kotlin_context_menu_host.kt", "kotlin_converter_host.kt", "kotlin_custom_export_platform.kt", "kotlin_custom_export_platform_host.kt", "kotlin_debugger_host.kt", "kotlin_debugger_plugin.kt", "kotlin_editor_inspection.kt", "kotlin_editor_layout.kt", "kotlin_editor_owned_dock.kt", "kotlin_editor_play.kt", "kotlin_editor_scene_state.kt", "kotlin_editor_script.kt", "kotlin_export_customization.kt", "kotlin_export_plugin.kt", "kotlin_export_plugin_options.kt", "kotlin_export_preset_options.kt", "kotlin_gizmo_host.kt", "kotlin_gizmo_plugin.kt", "kotlin_import_plugin.kt", "kotlin_inspector_host.kt", "kotlin_inspector_probe.kt", "kotlin_main_screen_probe.kt", "kotlin_pipeline_host.kt", "kotlin_plugin_probe.kt", "kotlin_post_import_host.kt", "kotlin_post_import_plugin.kt", "kotlin_post_import_script.kt", "kotlin_preview_generator.kt", "kotlin_preview_metadata_generator.kt", "kotlin_resource_converter.kt", "kotlin_resource_picker_probe.kt", "kotlin_scene_importer.kt", "kotlin_scene_importer_host.kt", "kotlin_scene_subresource_options.kt", "kotlin_syntax_highlighter.kt", "kotlin_syntax_highlighter_host.kt", "kotlin_tooltip.kt", "kotlin_tooltip_host.kt", "kotlin_translation_host.kt", "kotlin_translation_parser.kt"],
		"L-c", "editor-only bases: %s" % str(editor_only))
	var seen := {}
	for file in mapping:
		var klass: String = mapping[file]
		_check(not seen.has(klass), "L-c", "%s and %s both resolved to %s — the registry is mapping paths to one class" % [seen.get(klass, "?"), file, klass])
		seen[klass] = file
	var helpers_on_disk := files.filter(func(f): return HELPER_FILES.has(f)).size()
	_check(helpers_on_disk == HELPER_FILES.size(), "L-c", "expected the helper files %s on disk, found %d" % [str(HELPER_FILES), helpers_on_disk])
	_check(mapping.size() == files.size() - helpers_on_disk - editor_only.size(), "L-c",
		"only %d of %d script files resolved to a class" % [mapping.size(), files.size() - helpers_on_disk - editor_only.size()])

	# The harness diffs this line against the generator's own `generatedScriptPaths` map.
	var pairs := []
	for file in mapping:
		pairs.append("%s=%s" % [file, mapping[file]])
	pairs.sort()
	print("PHASE1L_MAP=", ",".join(pairs))

	# L-d: a path that exists on disk but is not in the registry has to fail, not fall back. Since B6b the failure
	# starts one step earlier: `_exists` answers from the registry too, so the engine's `FileAccess::exists` default
	# no longer vouches for a file the build never compiled a table for. Both halves are asserted — the write really
	# landed (`FileAccess`, which is the raw truth), and the loader still says the resource is not there.
	if not _write_stray():
		print("PHASE1L_STRAY_SKIPPED res:// is not writable in this run")
	else:
		var before := _value(loader.probe_state(), "load_unbound=")
		_check(FileAccess.file_exists(STRAY_PATH), "L-d", "the stray file never reached the disk, so the refusal below proves nothing")
		_check(not ResourceLoader.exists(STRAY_PATH), "L-d", "an unregistered path answered exists() — the registry is the only answer now")
		var stray = ResourceLoader.load(STRAY_PATH)
		var after := _value(loader.probe_state(), "load_unbound=")
		print("PHASE1L_STRAY=", str(stray), " load_unbound=", before, "->", after)
		_check(stray == null, "L-d", "an unregistered path loaded as %s — the loader fell back to a default class" % str(stray))
		_check(after == before + 1.0, "L-d", "the refusal was not counted: load_unbound %d -> %d" % [before, after])
		_remove_stray()

	await _cleanup()

func _release_values() -> void:
	for value in values:
		if is_instance_valid(value) and not value is RefCounted:
			value.free()
	values.clear()

# L-e: release in reference-taking order — the instances first, then the Script resources, then the loader.
func _cleanup() -> void:
	if loader != null:
		ResourceLoader.remove_resource_format_loader(loader)
		loader = null
	for i in range(nodes.size() - 1, -1, -1):
		var node = nodes[i]
		if node != null and is_instance_valid(node):
			remove_child(node)
			node.free()
	nodes = []
	_release_values()
	await get_tree().process_frame
	await get_tree().process_frame
	scripts.clear()
	await get_tree().process_frame
	await get_tree().process_frame

	# L-f: the counters have to be back to "only the probe and the language's base script are alive".
	var probe = KotlinScript.new()
	var tail: String = probe.probe_state()
	print("PHASE1L_TAIL_STATE=", tail)
	probe = null
	await get_tree().process_frame
	await get_tree().process_frame

	var expected_alive := 1.0 + _value(tail, "base_live=")
	_check(_value(tail, "created=") == _value(tail, "freed=") + expected_alive, "L-f",
		"KotlinScript objects outlived the run: created=%d freed=%d base_live=%d" % [
			_value(tail, "created="), _value(tail, "freed="), _value(tail, "base_live=")])
	_check(_value(tail, "instances_alive=") == 0.0, "L-f", "script instances survived their nodes: %s" % tail)
	_check(_value(tail, "script_refs_held=") == 0.0, "L-f", "a Script reference was never dropped: %s" % tail)
	_check(_value(tail, "pending_release=") == 0.0, "L-f", "the deferred release queue never drained: %s" % tail)
	_check(_value(tail, "bind_miss=") == 0.0, "L-f", "a bind was refused: %s" % tail)
	_check(_value(tail, "unbound=") == 0.0, "L-f", "a virtual answered without a class: %s" % tail)

	print("PHASE1L_RESULT failures=", failures)
	get_tree().quit(1 if failures > 0 else 0)

func _kt_files() -> Array:
	var out := []
	var dir := DirAccess.open(SCRIPT_DIR)
	if dir == null:
		return out
	dir.list_dir_begin()
	var name := dir.get_next()
	while name != "":
		if not dir.current_is_dir() and name.get_extension() == "kt":
			out.append(name)
		name = dir.get_next()
	dir.list_dir_end()
	out.sort()
	return out

# Written rather than committed: the point is a file the generator never saw.
func _write_stray() -> bool:
	var f := FileAccess.open(STRAY_PATH, FileAccess.WRITE)
	if f == null:
		return false
	f.store_string("package test.project\n\nclass StrayUnknown : GodotScript() {\n\tfunc kotlin_state() -> String { return \"script=StrayUnknown\" }\n}\n")
	f.close()
	return true

func _remove_stray() -> void:
	var dir := DirAccess.open(SCRIPT_DIR)
	if dir != null:
		dir.remove(STRAY_NAME)

func _check(condition: bool, case: String, detail: String) -> void:
	if not condition:
		failures += 1
		print("PHASE1L_FAIL ", case, ": ", detail)

func _value(state: String, key: String) -> float:
	var index := state.find(key)
	if index < 0:
		return -1.0
	return float(state.substr(index + key.length()).split(" ")[0])

func _value_of(state: String, key: String) -> String:
	var index := state.find(key)
	if index < 0:
		return ""
	return state.substr(index + key.length()).split(" ")[0]

func _names(list: Array) -> Array[String]:
	var parts: Array[String] = []
	for entry in list:
		parts.append(str(entry.get("name", "")))
	return parts
