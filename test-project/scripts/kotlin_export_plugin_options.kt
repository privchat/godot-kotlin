package test.project

import godot.api.EditorExportPlatform
import godot.api.EditorExportPlugin
import godot.api.hasMeta
import godot.scripting.ExportPresetOptions
import godot.scripting.PackedStringArray
import godot.scripting.StringName
import godot.scripting.Tool

@Tool
class KotlinExportPluginOptions : EditorExportPlugin() {
    private var replyMode = 0L
    private val enabledOption = StringName("publication/enabled")
    private val titleOption = StringName("publication/title")

    fun kotlin_state(): String = "script=KotlinExportPluginOptions"
    fun _get_name(): String = "Publication Options Plugin"

    fun configure_bad_reply(mode: Long) {
        replyMode = mode
    }

    fun _supports_platform(platform: EditorExportPlatform?): Boolean =
        platform?.hasMeta(StringName("publication_options_fixture")) == true

    fun _get_export_options(platform: EditorExportPlatform): ExportPresetOptions {
        if (!_supports_platform(platform)) return ExportPresetOptions(emptyList())
        val enabled = ExportPresetOptions.Option.Toggle(enabledOption.text, false, updateVisibility = true)
        val title = ExportPresetOptions.Option.Text(titleOption.text, "", required = replyMode == 2L)
        return ExportPresetOptions(if (replyMode == 1L) listOf(enabled, title, enabled) else listOf(enabled, title))
    }

    fun _get_export_option_visibility(platform: EditorExportPlatform, option: String): Boolean =
        option != titleOption.text || isEnabled()

    fun _get_export_option_warning(platform: EditorExportPlatform, option: String): String =
        if (option == titleOption.text && isEnabled() && title().isNullOrEmpty()) "Set a publication title." else ""

    fun _get_export_features(platform: EditorExportPlatform, debug: Boolean): PackedStringArray =
        PackedStringArray(if (_supports_platform(platform)) listOf("publication_${mode(debug)}") else emptyList())

    fun _export_begin(features: PackedStringArray, debug: Boolean, path: String, flags: Long) {
        val value = title()
        if (isEnabled() && !value.isNullOrEmpty()) {
            val bytes = "${mode(debug)}:$value".encodeToByteArray().map { it.toUByte().toLong() }
            addFile("res://publication/options.txt", bytes, false)
        }
    }

    private fun isEnabled(): Boolean = getOption(enabledOption) == true

    private fun title(): String? = getOption(titleOption) as? String

    private fun mode(debug: Boolean): String = if (debug) "debug" else "release"
}
