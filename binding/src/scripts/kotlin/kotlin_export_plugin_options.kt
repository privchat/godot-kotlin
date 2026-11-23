package test.project

import godot.api.EditorExportPlatform
import godot.api.EditorExportPlugin
import godot.api.hasMeta
import godot.scripting.ExportPresetOptions
import godot.scripting.ExportPresetOverrides
import godot.scripting.PackedStringArray
import godot.scripting.StringName
import godot.scripting.Tool
import godot.scripting.Vector2i

@Tool
class KotlinExportPluginOptions : EditorExportPlugin() {
    private var replyMode = 0L
    private var overrideMode = 0L
    private val enabledOption = StringName("publication/enabled")
    private val titleOption = StringName("publication/title")
    private val lockOption = StringName("publication/lock")
    private val buildOption = StringName("publication/build_sequence")
    private val qualityOption = StringName("publication/quality")
    private val resolutionOption = StringName("publication/resolution")
    private val formatOption = StringName("publication/format")

    fun kotlin_state(): String = "script=KotlinExportPluginOptions"
    fun _get_name(): String = "Publication Options Plugin"

    fun configure_bad_reply(mode: Long) {
        replyMode = mode
    }

    fun configure_bad_override(mode: Long) {
        overrideMode = mode
    }

    fun _supports_platform(platform: EditorExportPlatform?): Boolean =
        platform?.hasMeta(StringName("publication_options_fixture")) == true

    fun _get_export_options(platform: EditorExportPlatform): ExportPresetOptions {
        if (!_supports_platform(platform)) return ExportPresetOptions(emptyList())
        val enabled = ExportPresetOptions.Option.Toggle(enabledOption.text, false, updateVisibility = true)
        val title = ExportPresetOptions.Option.Text(titleOption.text, "", required = replyMode == 2L)
        val lock = ExportPresetOptions.Option.Toggle(lockOption.text, false, updateVisibility = true)
        val options = listOf(
            enabled, title, lock,
            ExportPresetOptions.Option.Integer(buildOption.text, 9007199254740993L),
            ExportPresetOptions.Option.Decimal(qualityOption.text, 0.25, ExportPresetOptions.DecimalRange(0.0, 1.0, 0.25)),
            ExportPresetOptions.Option.Vector2i(resolutionOption.text, Vector2i(1280, 720)),
            ExportPresetOptions.Option.Choice(formatOption.text, 1, listOf("Fast", "Balanced", "Compact")),
        )
        val malformed = when (replyMode) {
            1L -> enabled
            3L -> ExportPresetOptions.Option.Choice("publication/broken", 0, listOf("bad,choice"))
            4L -> ExportPresetOptions.Option.Decimal("publication/broken", Double.NaN)
            5L -> ExportPresetOptions.Option.Decimal("publication/broken", 0.5, ExportPresetOptions.DecimalRange(1.0, 0.0, 0.25))
            else -> null
        }
        return ExportPresetOptions(if (malformed == null) options else options + malformed)
    }

    fun _get_export_options_overrides(platform: EditorExportPlatform): ExportPresetOverrides {
        if (!_supports_platform(platform) || getOption(lockOption) != true) return ExportPresetOverrides(emptyList())
        val enabled = ExportPresetOverrides.Entry.Toggle(enabledOption.text, true)
        val title = ExportPresetOverrides.Entry.Text(titleOption.text, "锁定 β")
        val values = when (overrideMode) {
            1L -> listOf(enabled, title, title)
            2L -> listOf(enabled, title, ExportPresetOverrides.Entry.Text("publication/../invalid", "wrong"))
            3L -> listOf(enabled, ExportPresetOverrides.Entry.Text(titleOption.text, "x".repeat(4097)))
            4L -> listOf(enabled, title, ExportPresetOverrides.Entry.Decimal(qualityOption.text, Double.POSITIVE_INFINITY))
            else -> listOf(
                enabled, title,
                ExportPresetOverrides.Entry.Integer(buildOption.text, 9223372036854775806L),
                ExportPresetOverrides.Entry.Decimal(qualityOption.text, 0.5),
                ExportPresetOverrides.Entry.Vector2i(resolutionOption.text, Vector2i(640, 360)),
                ExportPresetOverrides.Entry.Integer(formatOption.text, 0L),
            )
        }
        return ExportPresetOverrides(values)
    }

    fun _get_export_option_visibility(platform: EditorExportPlatform, option: String): Boolean =
        option != titleOption.text || isEnabled()

    fun _get_export_option_warning(platform: EditorExportPlatform, option: String): String =
        if (option == titleOption.text && isEnabled() && title().isNullOrEmpty()) "Set a publication title." else ""

    fun _get_export_features(platform: EditorExportPlatform, debug: Boolean): PackedStringArray =
        PackedStringArray(if (_supports_platform(platform)) listOf("publication_${mode(debug)}") else emptyList())

    fun _export_begin(features: PackedStringArray, debug: Boolean, path: String, flags: Long) {
        val value = title()
        if (!isEnabled() || value.isNullOrEmpty()) return
        val build = getOption(buildOption) as? Long ?: return
        val quality = getOption(qualityOption) as? Double ?: return
        val size = getOption(resolutionOption) as? Vector2i ?: return
        val format = getOption(formatOption) as? Long ?: return
        if (build < 0L || quality !in 0.0..1.0 || size.x <= 0 || size.y <= 0 || format !in 0L..2L) return
        val description = "${mode(debug)}:$value|$build|${(quality * 100).toInt()}|${size.x}x${size.y}|$format"
        addFile("res://publication/options.txt", description.encodeToByteArray().map { it.toUByte().toLong() }, false)
    }

    private fun isEnabled(): Boolean = getOption(enabledOption) == true

    private fun title(): String? = getOption(titleOption) as? String

    private fun mode(debug: Boolean): String = if (debug) "debug" else "release"
}
