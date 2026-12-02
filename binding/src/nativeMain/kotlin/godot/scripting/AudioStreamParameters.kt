package godot.scripting

/**
 * Property metadata returned by AudioStream._get_parameter_list.
 *
 * A list holds up to 64 unique ASCII identifier names and scalar defaults. Float values must be finite and text
 * defaults may contain up to 4096 UTF-16 code units. Integer defaults can declare indexed enum choices. The engine receives an empty typed list if any record is invalid.
 */
class AudioStreamParameters(parameters: List<Parameter>) {
    internal val parameters = parameters.toList()

    data class Parameter(val name: String, val default: Default, val enumChoices: EnumChoices? = null)

    /** One to 32 unique labels. The integer default selects a zero-based label. */
    class EnumChoices(labels: List<String>) {
        internal val labels = labels.toList()
    }

    sealed interface Default {
        data class Toggle(val value: Boolean) : Default
        data class Integer(val value: Long) : Default
        data class Decimal(val value: Double) : Default
        data class Text(val value: String) : Default
    }
}
