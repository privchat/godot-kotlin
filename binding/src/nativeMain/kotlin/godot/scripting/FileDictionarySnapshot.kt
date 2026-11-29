package godot.scripting

import godot.api.VariantType

/** A read-only serialized Dictionary whose supported builtin type tags survive Variant round trips. */
class FileDictionarySnapshot internal constructor(
    val keyType: VariantType,
    val valueType: VariantType,
    private val snapshot: Map<Any?, Any?>,
) : AbstractMap<Any?, Any?>() {
    override val size: Int get() = snapshot.size

    override fun get(key: Any?): Any? = snapshot[lookupKey(key)]

    override fun containsKey(key: Any?): Boolean = snapshot.containsKey(lookupKey(key))

    // Godot considers the signs of zero identical for Dictionary lookup. Keep the stored sign
    // in entries, where it can be re-encoded byte for byte. Kotlin's boxed NaNs already compare equal.
    private fun lookupKey(key: Any?): Any? =
        if (key is Double && key == 0.0 && !snapshot.containsKey(key)) -key else key

    override fun containsValue(value: Any?): Boolean = snapshot.containsValue(value)

    override val entries: Set<Map.Entry<Any?, Any?>> get() = snapshot.map { Entry(it.key, it.value) }.toSet()

    private class Entry(override val key: Any?, override val value: Any?) : Map.Entry<Any?, Any?> {
        override fun equals(other: Any?): Boolean =
            other is Map.Entry<*, *> && key == other.key && value == other.value

        override fun hashCode(): Int = (key?.hashCode() ?: 0) xor (value?.hashCode() ?: 0)
    }
}
