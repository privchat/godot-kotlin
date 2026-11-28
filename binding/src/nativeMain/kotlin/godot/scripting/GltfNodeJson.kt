package godot.scripting

/**
 * Detached node, node-extension or texture JSON from GLTFDocumentExtension's import callbacks.
 * Engine objects are never stored in this snapshot.
 */
class GltfNodeJson internal constructor(internal val fields: Map<String, Value>) {
    val size: Int get() = fields.size
    operator fun get(key: String): Value? = fields[key]

    companion object {
        fun obj(fields: Map<String, Value>): Value.Object = Value.Object(GltfNodeJson(fields.toMap()))
        fun array(values: List<Value>): Value.Array = Value.Array(values.toList())
    }

    sealed interface Value {
        data object Nil : Value
        data class Text(val value: String) : Value
        data class Integer(val value: Long) : Value
        data class Number(val value: Double) : Value
        data class Flag(val value: Boolean) : Value
        data class Object(val value: GltfNodeJson) : Value

        class Array internal constructor(internal val values: List<Value>) : Value {
            val size: Int get() = values.size
            operator fun get(index: Int): Value = values[index]
        }
    }
}
