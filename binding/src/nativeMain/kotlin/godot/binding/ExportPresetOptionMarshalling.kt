@file:OptIn(ExperimentalForeignApi::class)

package godot.binding

import godot.gdext.GDEXTENSION_VARIANT_TYPE_BOOL
import godot.gdext.GDEXTENSION_VARIANT_TYPE_STRING
import godot.scripting.ExportPresetOptions
import godot.scripting.ExportPresetOverrides
import kotlinx.cinterop.ExperimentalForeignApi

private const val MAX_EXPORT_PRESET_OPTIONS = 32
private const val MAX_EXPORT_OPTION_NAME = 128
private const val MAX_EXPORT_OPTION_TEXT_BYTES = 4096

private fun validExportOptionName(name: String): Boolean =
    name.length in 1..MAX_EXPORT_OPTION_NAME && name.split('/').all { segment ->
        segment.isNotEmpty() && segment != "." && segment != ".." &&
            segment.all { it in 'a'..'z' || it in 'A'..'Z' || it in '0'..'9' || it in "_.-" }
    }

private fun validExportOptionText(text: String): Boolean =
    text.length <= MAX_EXPORT_OPTION_TEXT_BYTES && '\u0000' !in text &&
        text.encodeToByteArray().size <= MAX_EXPORT_OPTION_TEXT_BYTES

/** Build all rows before publishing the typed Array[Dictionary] consumed by Godot's exporter. */
internal fun exportPresetOptionItems(value: ExportPresetOptions, forPlugin: Boolean): List<CValue.Entries>? {
    if (value.options.size > MAX_EXPORT_PRESET_OPTIONS) return null
    val names = mutableSetOf<String>()
    return value.options.map { option ->
        if (!validExportOptionName(option.name) || !names.add(option.name) || (forPlugin && option.required)) return null
        val (type, default) = when (option) {
            is ExportPresetOptions.Option.Toggle -> GDEXTENSION_VARIANT_TYPE_BOOL to CValue.Flag(option.defaultValue)
            is ExportPresetOptions.Option.Text -> {
                val text = option.defaultValue
                if (!validExportOptionText(text)) return null
                GDEXTENSION_VARIANT_TYPE_STRING to CValue.Text(text)
            }
        }
        val property = listOf("name" to CValue.Name(option.name), "type" to CValue.Number(type.toLong()))
        val settings = listOf("default_value" to default, "update_visibility" to CValue.Flag(option.updateVisibility))
        val fields = if (forPlugin) listOf("option" to CValue.Entries(property)) + settings
        else property + settings + ("required" to CValue.Flag(option.required))
        CValue.Entries(fields)
    }
}

/** Materialize and check the complete override dictionary before updating the preset. */
internal fun exportPresetOverrideValues(value: ExportPresetOverrides): CValue.Entries? {
    if (value.entries.size > MAX_EXPORT_PRESET_OPTIONS) return null
    val names = mutableSetOf<String>()
    val values = value.entries.map { entry ->
        if (!validExportOptionName(entry.name) || !names.add(entry.name)) return null
        val scalar = when (entry) {
            is ExportPresetOverrides.Entry.Toggle -> CValue.Flag(entry.value)
            is ExportPresetOverrides.Entry.Text -> {
                if (!validExportOptionText(entry.value)) return null
                CValue.Text(entry.value)
            }
        }
        entry.name to scalar
    }
    return CValue.Entries(values)
}
