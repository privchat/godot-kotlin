package godot.scripting

import godot.api.VariantType
import godot.binding.createDictionaryVariantKey

/** An ordered, detached Dictionary key for serialized Variant dictionaries. */
class DictionaryVariantKey internal constructor(
    entries: List<Pair<String, Any?>>,
    val keyType: VariantType,
    val valueType: VariantType,
    private val engineHash: Long,
) {
    private val snapshot = entries.toList()
    val entries: List<Pair<String, Any?>> get() = snapshot.toList()

    internal val sizeWithChildren: Int = snapshot.sumOf { (_, value) ->
        1 + when (value) {
            is ArrayDictionaryKey -> value.sizeWithChildren
            is DictionaryVariantKey -> value.sizeWithChildren
            else -> 0
        }
    }

    internal val depth: Int = 1 + (snapshot.maxOfOrNull { (_, value) ->
        when (value) {
            is ArrayDictionaryKey -> value.depth
            is DictionaryVariantKey -> value.depth
            else -> 0
        }
    } ?: 0)

    private val mapping: Map<String, Any?> = snapshot.associate { (key, value) ->
        key to when {
            value is DictionaryVariantKey -> value.mapping
            value is Double && value == 0.0 -> 0.0
            else -> value
        }
    }

    // Godot first checks its order-sensitive hash, then compares the mapping, ignoring types of the container itself.
    override fun equals(other: Any?): Boolean =
        other is DictionaryVariantKey && engineHash == other.engineHash && mapping == other.mapping

    override fun hashCode(): Int = engineHash.toInt()

    companion object {
        /** Stages an ordered key through the live Godot engine. Call on the engine thread. */
        fun create(
            entries: List<Pair<String, Any?>>,
            keyType: VariantType = VariantType.NIL,
            valueType: VariantType = VariantType.NIL,
        ): DictionaryVariantKey = createDictionaryVariantKey(entries, keyType, valueType)
    }
}
