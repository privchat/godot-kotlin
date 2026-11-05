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

const KotlinExportPlugin := preload("res://addons/godot-kotlin/kotlin_export_plugin.gd")

var _export_plugin: EditorExportPlugin = null

func _enter_tree() -> void:
	_export_plugin = KotlinExportPlugin.new()
	add_export_plugin(_export_plugin)

func _exit_tree() -> void:
	if _export_plugin != null:
		remove_export_plugin(_export_plugin)
		_export_plugin = null
