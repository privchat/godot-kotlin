package test.project

import godot.api.EditorExportPlatformExtension
import godot.api.EditorExportPreset
import godot.api.GodotError
import godot.api.call
import godot.scripting.ExportPresetOptions
import godot.scripting.PackedStringArray
import godot.scripting.StringName
import godot.scripting.Basis
import godot.scripting.Projection
import godot.scripting.Vector4
import godot.scripting.Tool

@Tool
class KotlinExportPresetOptions : EditorExportPlatformExtension() {
    private var malformed = false
    private var cleanupCount = 0L

    private val originalBasis = Basis(1.0, 0.25, 0.0, 0.0, 2.0, 0.5, 0.5, 0.0, 3.0)
    private val selectedBasis = Basis(2.0, 0.0, -0.25, 0.5, 3.0, 0.0, 0.0, 0.25, 4.0)
    private val originalProjection = Projection(
        Vector4(1.0, 0.0, 0.25, 0.0), Vector4(0.0, 2.0, 0.0, 0.0),
        Vector4(0.0, 0.0, 3.0, -1.0), Vector4(0.0, 0.0, -2.0, 1.0),
    )
    private val selectedProjection = Projection(
        Vector4(2.0, 0.5, 0.0, 0.0), Vector4(0.0, 3.0, -0.25, 0.0),
        Vector4(0.0, 0.0, 4.0, -1.0), Vector4(0.0, 0.0, -3.0, 1.0),
    )

    fun kotlin_state(): String = "script=KotlinExportPresetOptions"

    fun _cleanup() {
        cleanupCount++
    }

    fun fixture_cleanup_count(): Long = cleanupCount

    fun configure_bad_reply(enabled: Boolean) {
        malformed = enabled
    }

    fun _get_name(): String = "Preset Options Probe"
    fun _get_os_name(): String = "PresetOptionsProbe"
    fun _get_platform_features(): PackedStringArray = PackedStringArray(listOf("export_preset_options"))
    fun _get_preset_features(preset: EditorExportPreset): PackedStringArray = PackedStringArray(emptyList())

    fun _get_export_options(): ExportPresetOptions {
        val enableOption = ExportPresetOptions.Option.Toggle("probe/enabled", false, updateVisibility = true)
        val titleOption = ExportPresetOptions.Option.Text("probe/title", "", required = true)
        val options = listOf(
            enableOption, titleOption,
            ExportPresetOptions.Option.Basis("probe/basis", originalBasis),
            ExportPresetOptions.Option.Projection("probe/projection", originalProjection),
        )
        return ExportPresetOptions(if (malformed) options + enableOption else options)
    }

    fun _get_export_option_visibility(preset: EditorExportPreset, option: String): Boolean =
        option != "probe/title" || enabled(preset)

    fun _get_export_option_warning(preset: EditorExportPreset, option: StringName): String =
        if (option == StringName("probe/title") && enabled(preset) && title(preset).isNullOrEmpty()) "A title is required." else ""

    fun _export_project(preset: EditorExportPreset, debug: Boolean, path: String, flags: Long): Long {
        if (!enabled(preset) || title(preset).isNullOrEmpty()) return GodotError.ERR_INVALID_PARAMETER.value
        if (preset.call(StringName("get"), "probe/basis") != selectedBasis ||
            preset.call(StringName("get"), "probe/projection") != selectedProjection
        ) return GodotError.ERR_INVALID_PARAMETER.value
        return savePack(preset, debug, path)["result"] as? Long ?: GodotError.FAILED.value
    }

    private fun enabled(preset: EditorExportPreset): Boolean =
        preset.call(StringName("get"), "probe/enabled") == true

    private fun title(preset: EditorExportPreset): String? =
        preset.call(StringName("get"), "probe/title") as? String
}
