package godot.scripting

/** Detached JSON from GLTFDocumentExtension._import_node. Engine objects are never stored in this snapshot. */
class GltfNodeJson internal constructor(private val fields: Map<String, Value>) {
    val size: Int get() = fields.size
    operator fun get(key: String): Value? = fields[key]

    sealed interface Value {
        data object Nil : Value
        data class Text(val value: String) : Value
        data class Integer(val value: Long) : Value
        data class Number(val value: Double) : Value
        data class Flag(val value: Boolean) : Value
        data class Object(val value: GltfNodeJson) : Value

        class Array internal constructor(private val values: List<Value>) : Value {
            val size: Int get() = values.size
            operator fun get(index: Int): Value = values[index]
        }
    }
}
