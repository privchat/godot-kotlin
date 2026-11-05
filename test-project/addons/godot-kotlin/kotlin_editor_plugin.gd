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
const KotlinBuildPanel := preload("res://addons/godot-kotlin/kotlin_build_panel.gd")

var _export_plugin: EditorExportPlugin = null
var _build_panel: Control = null

func _enter_tree() -> void:
	_export_plugin = KotlinExportPlugin.new()
	add_export_plugin(_export_plugin)
	_build_panel = KotlinBuildPanel.new()
	add_control_to_bottom_panel(_build_panel, "Kotlin Build")
	Engine.set_meta("godot_kotlin_build_panel", _build_panel)
	Engine.set_meta("godot_kotlin_plugin", self)

func show_build_panel() -> void:
	if _build_panel != null:
		make_bottom_panel_item_visible(_build_panel)

func _exit_tree() -> void:
	if _export_plugin != null:
		remove_export_plugin(_export_plugin)
		_export_plugin = null
	if _build_panel != null:
		Engine.remove_meta("godot_kotlin_build_panel")
		Engine.remove_meta("godot_kotlin_plugin")
		remove_control_from_bottom_panel(_build_panel)
		_build_panel.queue_free()
		_build_panel = null
