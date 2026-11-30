package godot.scripting

/** A detached snapshot for `XRInterfaceExtension._get_system_info` with Godot StringName keys. */
class XrSystemInfo(fields: Map<StringName, Field> = emptyMap()) {
    sealed interface Field {
        data class Text(val value: String) : Field
        data class Integer(val value: Long) : Field
        data class Decimal(val value: Double) : Field
        data class Flag(val value: Boolean) : Field
    }

    val fields: Map<StringName, Field> = fields.toMap()
}
