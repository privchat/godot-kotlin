@tool
extends EditorPlugin

# P1-8b — the editor half of a source-free Kotlin export.
#
# An export writes `.godot/global_script_class_cache.cfg` filtered down to the paths it exports
# (editor/export/editor_export_platform.cpp:1851-1868), so a `@GlobalClass` Kotlin script only survives into the
# product if its `.kt` path is one of them. The presets therefore list `scripts/*.kt` in `include_filter`, and the
# export plugin below `skip()`s every one of those files: the path is in the export set, the bytes are never
# stored (`do_export = false` when the plugin skipped, :1529-1531). The compiled path registry answers every load,
# so the product needs no source at all.

#
# P3-3 — and the editor's Kotlin build panel (kotlin_build_panel.gd): one-click staged build, the errors it printed
# as a list, and "open at file:line".

const KotlinExportPlugin := preload("res://addons/godot-kotlin/kotlin_export_plugin.gd")
const KotlinExactInt64Inspector := preload("res://addons/godot-kotlin/kotlin_exact_int64_inspector.gd")
const KotlinBuildPanel := preload("res://addons/godot-kotlin/kotlin_build_panel.gd")

var _export_plugin: EditorExportPlugin = null
var _exact_int64_inspector: EditorInspectorPlugin = null
var _build_panel: Control = null

func _enter_tree() -> void:
	_export_plugin = KotlinExportPlugin.new()
	add_export_plugin(_export_plugin)
	_exact_int64_inspector = KotlinExactInt64Inspector.new()
	add_inspector_plugin(_exact_int64_inspector)
	_build_panel = KotlinBuildPanel.new()
	add_control_to_bottom_panel(_build_panel, "Kotlin Build")
	Engine.set_meta("godot_kotlin_build_panel", _build_panel)
	Engine.set_meta("godot_kotlin_plugin", self)

# P3-4 — a running editor keeps the library image it mapped (the staged build replaces the file by rename, and an
# in-process extension reload is not shipped), so a new script or method reaches the editor through a restart:
# unsaved scenes are saved and reopened by the new process. The build panel's "Restart Editor" button calls this.
func restart_editor_after_build() -> void:
	if EditorInterface.is_playing_scene():
		EditorInterface.stop_playing_scene()
	# `restart_editor(true)` saves through `_save_scene_with_preview` and restarts in the same call, which measured as
	# losing the edit (P3-4: speed reopened as 1.0). Save first, let the save land, then restart.
	EditorInterface.save_all_scenes()
	for i in 10:
		await get_tree().process_frame
	EditorInterface.restart_editor(false)

func show_build_panel() -> void:
	if _build_panel != null:
		make_bottom_panel_item_visible(_build_panel)

func _exit_tree() -> void:
	if _exact_int64_inspector != null:
		remove_inspector_plugin(_exact_int64_inspector)
		_exact_int64_inspector = null
	if _export_plugin != null:
		remove_export_plugin(_export_plugin)
		_export_plugin = null
	if _build_panel != null:
		Engine.remove_meta("godot_kotlin_build_panel")
		Engine.remove_meta("godot_kotlin_plugin")
		remove_control_from_bottom_panel(_build_panel)
		_build_panel.queue_free()
		_build_panel = null
