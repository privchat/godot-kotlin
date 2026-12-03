package godot.scripting

import godot.api.PropertyHint

/** Option defaults and values supported by a typed EditorImportPlugin. */
sealed interface EditorImportValue {
    data class Toggle(val value: Boolean) : EditorImportValue
    data class Integer(val value: Long) : EditorImportValue
    data class Decimal(val value: Double) : EditorImportValue
    data class Text(val value: String) : EditorImportValue
    data class Name(val value: StringName) : EditorImportValue
    /** Two native signed Int32 components for EditorImportPlugin options. */
    data class Vector2i(val value: godot.scripting.Vector2i) : EditorImportValue
}

/** Declarations for `EditorImportPlugin._get_import_options` and `EditorSceneFormatImporter._get_import_options`.
 * An invalid row refuses the whole schema. Scene format importers accept usage flags through `Int.MAX_VALUE`,
 * the positive range of the native `add_import_option_advanced` parameter. */
class EditorImportSchema(val options: List<Option>) {
    data class Option(
        val name: String,
        val defaultValue: EditorImportValue,
        val hint: PropertyHint = PropertyHint.NONE,
        val hintString: String = "",
        val usage: Long = 6L,
    )
}

/** A detached copy of native option values for import or visibility callbacks. */
class EditorImportValues internal constructor(private val values: Map<StringName, EditorImportValue>) {
    val size: Int get() = values.size

    operator fun get(name: StringName): EditorImportValue? = values[name]

    fun boolean(name: StringName): Boolean? = (values[name] as? EditorImportValue.Toggle)?.value
    fun integer(name: StringName): Long? = (values[name] as? EditorImportValue.Integer)?.value
    fun decimal(name: StringName): Double? = (values[name] as? EditorImportValue.Decimal)?.value
    fun string(name: StringName): String? = (values[name] as? EditorImportValue.Text)?.value
    fun name(key: StringName): StringName? = (values[key] as? EditorImportValue.Name)?.value
    fun vector2i(name: StringName): Vector2i? = (values[name] as? EditorImportValue.Vector2i)?.value
}
