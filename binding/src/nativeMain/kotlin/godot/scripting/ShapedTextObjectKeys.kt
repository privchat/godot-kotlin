package godot.scripting

/** Detached keys of inline objects in a `TextServerExtension` shaped buffer. */
class ShapedTextObjectKeys(keys: List<Key> = emptyList()) {
    sealed interface Key {
        data class Text(val value: String) : Key
        data class Name(val value: StringName) : Key
        data class Path(val value: NodePath) : Key
        data class Integer(val value: Long) : Key
    }

    val keys: List<Key> = keys.toList()
}
