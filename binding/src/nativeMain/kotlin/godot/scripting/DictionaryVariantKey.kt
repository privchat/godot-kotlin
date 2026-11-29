package godot.scripting

import godot.api.VariantType
import godot.binding.createDictionaryVariantKey

/** An ordered, detached Dictionary key for serialized Variant dictionaries. */
class DictionaryVariantKey internal constructor(
    entries: List<Pair<Any?, Any?>>,
    val keyType: VariantType,
    val valueType: VariantType,
    private val engineHash: Long,
    val valueClassName: String,
    val valueScript: RefCounted?,
    val keyClassName: String,
    val keyScript: RefCounted?,
) {
    private val snapshot = entries.toList()
    /** The exact ordered entries, with the key types preserved. */
    val variantEntries: List<Pair<Any?, Any?>> get() = snapshot.toList()

    /** Convenience view for the original string-key API. Use [variantEntries] for other keys. */
    val entries: List<Pair<String, Any?>> get() = snapshot.map { (key, value) ->
        require(key is String) { "Use variantEntries for non-string Dictionary keys" }
        key to value
    }

    internal val sizeWithChildren: Int = snapshot.sumOf { (key, value) ->
        1 + compoundKeyChildSize(key) + compoundKeyChildSize(value)
    }

    internal val depth: Int = 1 + (snapshot.maxOfOrNull { (key, value) ->
        maxOf(compoundKeyChildDepth(key), compoundKeyChildDepth(value))
    } ?: 0)

    internal val semanticMapping: Map<Any?, Any?> = snapshot.associate { (key, value) ->
        val semanticKey = when (key) {
            is StringName -> key.text
            is ArrayDictionaryKey, is DictionaryVariantKey -> key
            else -> compoundKeySemanticValue(key)
        }
        semanticKey to compoundKeySemanticValue(value)
    }

    // Godot first checks its order-sensitive hash, then compares the mapping, ignoring types of the container itself.
    override fun equals(other: Any?): Boolean =
        other is DictionaryVariantKey && engineHash == other.engineHash && semanticMapping == other.semanticMapping

    override fun hashCode(): Int = engineHash.toInt()

    companion object {
        /** Stages an ordered key through the live Godot engine. Call on the engine thread. */
        fun create(
            entries: List<Pair<String, Any?>>,
            keyType: VariantType = VariantType.NIL,
            valueType: VariantType = VariantType.NIL,
        ): DictionaryVariantKey = createDictionaryVariantKey(entries, keyType, valueType)

        /** Construct a key with supported scalar and bounded compound dictionary entries. */
        fun createVariantEntries(
            entries: List<Pair<Any?, Any?>>,
            keyType: VariantType = VariantType.NIL,
            valueType: VariantType = VariantType.NIL,
        ): DictionaryVariantKey = createDictionaryVariantKey(entries, keyType, valueType)
    }
}

internal fun compoundKeyChildSize(value: Any?): Int = when (value) {
    is PackedArrayKey -> value.array.size
    is PackedArray -> value.size
    is ArrayDictionaryKey -> value.sizeWithChildren
    is DictionaryVariantKey -> value.sizeWithChildren
    else -> 0
}

internal fun compoundKeyChildDepth(value: Any?): Int = when (value) {
    is ArrayDictionaryKey -> value.depth
    is DictionaryVariantKey -> value.depth
    else -> 0
}
