@file:OptIn(ExperimentalForeignApi::class)

package godot.binding

import godot.api.PropertyHint
import godot.gdext.GDEXTENSION_VARIANT_TYPE_BOOL
import godot.gdext.GDEXTENSION_VARIANT_TYPE_FLOAT
import godot.gdext.GDEXTENSION_VARIANT_TYPE_INT
import godot.gdext.GDEXTENSION_VARIANT_TYPE_STRING
import godot.scripting.ExportPresetOptions
import godot.scripting.ExportPresetOverrides
import kotlinx.cinterop.ExperimentalForeignApi

private const val MAX_EXPORT_PRESET_OPTIONS = 32
private const val MAX_EXPORT_OPTION_NAME = 128
private const val MAX_EXPORT_OPTION_TEXT_BYTES = 4096
private const val MAX_EXPORT_CHOICES = 16
private const val MAX_EXPORT_CHOICE_BYTES = 64

private fun validExportOptionName(name: String): Boolean =
    name.length in 1..MAX_EXPORT_OPTION_NAME && name.split('/').all { segment ->
        segment.isNotEmpty() && segment != "." && segment != ".." &&
            segment.all { it in 'a'..'z' || it in 'A'..'Z' || it in '0'..'9' || it in "_.-" }
    }

private fun validExportOptionText(text: String): Boolean =
    text.length <= MAX_EXPORT_OPTION_TEXT_BYTES && '\u0000' !in text &&
        text.encodeToByteArray().size <= MAX_EXPORT_OPTION_TEXT_BYTES

private data class ExportOptionValue(
    val type: Long,
    val default: CValue,
    val hint: PropertyHint? = null,
    val hintString: String = "",
)

private fun exportMath(value: Any): ExportOptionValue? {
    val (kind, components) = mathComponents(value) ?: return null
    if (!kind.integer && components.any { !it.toFloat().isFinite() }) return null
    return ExportOptionValue(kind.variantType.toLong(), CValue.Prop(mathPropOf(kind, components)))
}

private fun exportOptionValue(option: ExportPresetOptions.Option): ExportOptionValue? {
    return when (option) {
        is ExportPresetOptions.Option.Toggle ->
            ExportOptionValue(GDEXTENSION_VARIANT_TYPE_BOOL.toLong(), CValue.Flag(option.defaultValue))
        is ExportPresetOptions.Option.Text ->
            if (validExportOptionText(option.defaultValue)) {
                ExportOptionValue(GDEXTENSION_VARIANT_TYPE_STRING.toLong(), CValue.Text(option.defaultValue))
            } else null
        is ExportPresetOptions.Option.Integer ->
            ExportOptionValue(GDEXTENSION_VARIANT_TYPE_INT.toLong(), CValue.Number(option.defaultValue))
        is ExportPresetOptions.Option.Vector2i -> exportMath(option.defaultValue)
        is ExportPresetOptions.Option.Color -> exportMath(option.defaultValue)
        is ExportPresetOptions.Option.Rect2i -> exportMath(option.defaultValue)
        is ExportPresetOptions.Option.Transform3D -> exportMath(option.defaultValue)
        is ExportPresetOptions.Option.Rect2 -> exportMath(option.defaultValue)
        is ExportPresetOptions.Option.Vector4 -> exportMath(option.defaultValue)
        is ExportPresetOptions.Option.Vector4i -> exportMath(option.defaultValue)
        is ExportPresetOptions.Option.Quaternion -> exportMath(option.defaultValue)
        is ExportPresetOptions.Option.Plane -> exportMath(option.defaultValue)
        is ExportPresetOptions.Option.AABB -> exportMath(option.defaultValue)
        is ExportPresetOptions.Option.Transform2D -> exportMath(option.defaultValue)
        is ExportPresetOptions.Option.Basis -> exportMath(option.defaultValue)
        is ExportPresetOptions.Option.Projection -> exportMath(option.defaultValue)
        is ExportPresetOptions.Option.Vector2 -> exportMath(option.defaultValue)
        is ExportPresetOptions.Option.Vector3 -> exportMath(option.defaultValue)
        is ExportPresetOptions.Option.Vector3i -> exportMath(option.defaultValue)
        is ExportPresetOptions.Option.Decimal -> {
            val value = option.defaultValue
            if (!value.isFinite()) return null
            val range = option.range ?: return ExportOptionValue(GDEXTENSION_VARIANT_TYPE_FLOAT.toLong(), CValue.Decimal(value))
            val span = range.maximum - range.minimum
            if (!range.minimum.isFinite() || !range.maximum.isFinite() || !span.isFinite() ||
                !range.step.isFinite() || range.step <= 0.0 || range.step > span ||
                value !in range.minimum..range.maximum) return null
            val hintString = "${range.minimum},${range.maximum},${range.step}"
            ExportOptionValue(GDEXTENSION_VARIANT_TYPE_FLOAT.toLong(), CValue.Decimal(value), PropertyHint.RANGE, hintString)
        }
        is ExportPresetOptions.Option.Choice -> {
            val choices = option.choices
            if (choices.size !in 1..MAX_EXPORT_CHOICES || option.defaultValue !in choices.indices ||
                choices.toSet().size != choices.size ||
                choices.any { label ->
                    label.isBlank() || label != label.trim() || label.any { it.isISOControl() || it == ',' || it == ':' } ||
                        label.length > MAX_EXPORT_CHOICE_BYTES || label.encodeToByteArray().size > MAX_EXPORT_CHOICE_BYTES
                }) return null
            ExportOptionValue(
                GDEXTENSION_VARIANT_TYPE_INT.toLong(), CValue.Number(option.defaultValue.toLong()),
                PropertyHint.ENUM, choices.joinToString(","),
            )
        }
    }
}

/** Build all rows before publishing the typed Array[Dictionary] consumed by Godot's exporter. */
internal fun exportPresetOptionItems(value: ExportPresetOptions, forPlugin: Boolean): List<CValue.Entries>? {
    if (value.options.size > MAX_EXPORT_PRESET_OPTIONS) return null
    val names = mutableSetOf<String>()
    return value.options.map { option ->
        if (!validExportOptionName(option.name) || !names.add(option.name) || (forPlugin && option.required)) return null
        val value = exportOptionValue(option) ?: return null
        val property = buildList {
            add("name" to CValue.Name(option.name))
            add("type" to CValue.Number(value.type))
            value.hint?.let {
                add("hint" to CValue.Number(it.value))
                add("hint_string" to CValue.Text(value.hintString))
            }
        }
        val settings = listOf("default_value" to value.default, "update_visibility" to CValue.Flag(option.updateVisibility))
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
            is ExportPresetOverrides.Entry.Integer -> CValue.Number(entry.value)
            is ExportPresetOverrides.Entry.Decimal -> {
                if (!entry.value.isFinite()) return null
                CValue.Decimal(entry.value)
            }
            is ExportPresetOverrides.Entry.Vector2i -> exportMath(entry.value)?.default ?: return null
            is ExportPresetOverrides.Entry.Color -> exportMath(entry.value)?.default ?: return null
            is ExportPresetOverrides.Entry.Rect2i -> exportMath(entry.value)?.default ?: return null
            is ExportPresetOverrides.Entry.Transform3D -> exportMath(entry.value)?.default ?: return null
            is ExportPresetOverrides.Entry.Rect2 -> exportMath(entry.value)?.default ?: return null
            is ExportPresetOverrides.Entry.Vector4 -> exportMath(entry.value)?.default ?: return null
            is ExportPresetOverrides.Entry.Vector4i -> exportMath(entry.value)?.default ?: return null
            is ExportPresetOverrides.Entry.Quaternion -> exportMath(entry.value)?.default ?: return null
            is ExportPresetOverrides.Entry.Plane -> exportMath(entry.value)?.default ?: return null
            is ExportPresetOverrides.Entry.AABB -> exportMath(entry.value)?.default ?: return null
            is ExportPresetOverrides.Entry.Transform2D -> exportMath(entry.value)?.default ?: return null
            is ExportPresetOverrides.Entry.Basis -> exportMath(entry.value)?.default ?: return null
            is ExportPresetOverrides.Entry.Projection -> exportMath(entry.value)?.default ?: return null
            is ExportPresetOverrides.Entry.Vector2 -> exportMath(entry.value)?.default ?: return null
            is ExportPresetOverrides.Entry.Vector3 -> exportMath(entry.value)?.default ?: return null
            is ExportPresetOverrides.Entry.Vector3i -> exportMath(entry.value)?.default ?: return null
            is ExportPresetOverrides.Entry.Text -> {
                if (!validExportOptionText(entry.value)) return null
                CValue.Text(entry.value)
            }
        }
        entry.name to scalar
    }
    return CValue.Entries(values)
}
