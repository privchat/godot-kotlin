package godot.scripting

/**
 * Detached arguments for MultiplayerAPIExtension._rpc. This is the payload received by
 * a custom multiplayer transport, so it contains no engine references or callbacks.
 * Unsupported values reject the complete RPC before the Kotlin handler runs.
 */
class MultiplayerRpcPayload internal constructor(val values: List<Value>) {
    sealed interface Value {
        data object Nil : Value
        data class Flag(val value: Boolean) : Value
        data class Integer(val value: Long) : Value
        data class Number(val value: Double) : Value
        data class Text(val value: String) : Value
        class Bytes internal constructor(val value: PackedByteArray) : Value
        class Int32s internal constructor(val value: PackedInt32Array) : Value
        class Array internal constructor(val values: List<Value>) : Value
        class Dictionary internal constructor(val entries: Map<String, Value>) : Value
    }
}
