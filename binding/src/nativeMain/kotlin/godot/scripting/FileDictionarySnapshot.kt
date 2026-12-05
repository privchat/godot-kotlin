package godot.scripting

import godot.api.VariantType
import godot.binding.DictionaryClasses
import godot.binding.MathKind
import godot.binding.MAX_CONTAINER_NESTING
import godot.binding.mathComponents

/** A read-only serialized Dictionary whose supported builtin type tags survive Variant round trips. */
class FileDictionarySnapshot internal constructor(
    val keyType: VariantType,
    val valueType: VariantType,
    private val snapshot: Map<Any?, Any?>,
    private val schema: DictionaryClasses,
    val keyScript: RefCounted?,
    val valueScript: RefCounted?,
) : AbstractMap<Any?, Any?>() {
    val keyClassName: String get() = schema.key
    val valueClassName: String get() = schema.value

    internal fun writeSchema(): DictionaryClasses {
        require(keyScript?.ownsReference != false && valueScript?.ownsReference != false) { "Dictionary Script lease was released" }
        return schema
    }

    private val objectKeys = snapshot.keys.filterIsInstance<GodotObject>().associateBy { it.instanceId }
    private val mathKeys = snapshot.keys.mapNotNull { key ->
        mathLookupKey(key)?.let { it to key }
    }.toMap()

    override val size: Int get() = snapshot.size

    override fun get(key: Any?): Any? = snapshot[lookupKey(key)]

    override fun containsKey(key: Any?): Boolean = snapshot.containsKey(lookupKey(key))

    // Keep original components in entries for serialization. Godot compares through its
    // single-precision math types and treats both signs of zero and NaN payloads as equal.
    private fun lookupKey(key: Any?): Any? {
        if (key is GodotObject) return objectKeys[key.instanceId] ?: key
        if (key is Double && key == 0.0 && !snapshot.containsKey(key)) return -key
        return mathLookupKey(key)?.let { mathKeys[it] } ?: key
    }

    private fun mathLookupKey(value: Any?): MathKey? {
        val (kind, components) = mathComponents(value) ?: return null
        if (kind.integer) return null
        return MathKey(kind, components.map(::float32KeyBits))
    }

    private data class MathKey(val kind: MathKind, val components: List<Int>)

    override fun containsValue(value: Any?): Boolean {
        // A borrowed wrapper and a retained wrapper can denote the same engine object.
        if (value is GodotObject) return snapshot.values.any { it is GodotObject && it.instanceId == value.instanceId }
        // Array.has (used by Dictionary.Values) treats String and StringName as equal text.
        val text = value.asStringLike()
        if (text != null) return snapshot.values.any { it.asStringLike() == text }
        // Packed variants are Lists in Kotlin, but Godot compares only matching packed tags.
        if (value is PackedArray) return snapshot.values.any { it is PackedArray && it.matchesPackedValue(value) }
        if (value is List<*> || value is Map<*, *>) {
            return snapshot.values.any { matchesNestedValue(it, value, 0) }
        }
        // Scalar FLOAT keeps its double precision, but Godot does not distinguish the signs of zero.
        if (value is Double && value == 0.0) return snapshot.values.any { it is Double && it == 0.0 }
        // Compare compound reals at the beta3 engine width, without changing the decoded values.
        val math = mathLookupKey(value) ?: return snapshot.containsValue(value)
        return snapshot.values.any { mathLookupKey(it) == math }
    }

    private fun Any?.asStringLike(): String? = when (this) {
        is String -> this
        is StringName -> text
        else -> null
    }

    private fun List<*>.matchesArrayValue(other: List<*>, depth: Int): Boolean {
        if (this is PackedArray || other is PackedArray) {
            return this is PackedArray && other is PackedArray && matchesPackedValue(other)
        }
        if (this === other) return true
        if (depth >= MAX_CONTAINER_NESTING || size != other.size) return false
        return indices.all { index -> matchesNestedValue(this[index], other[index], depth + 1) }
    }

    private fun matchesNestedValue(stored: Any?, query: Any?, depth: Int): Boolean = when {
        stored is List<*> || query is List<*> ->
            stored is List<*> && query is List<*> && stored.matchesArrayValue(query, depth)
        stored is Map<*, *> || query is Map<*, *> ->
            stored is Map<*, *> && query is Map<*, *> && stored.matchesDictionaryValue(query, depth)
        stored is GodotObject && query is GodotObject -> stored.instanceId == query.instanceId
        // Godot uses strict Variant tags for nested values. A scalar NaN is unequal.
        stored is Double && query is Double -> stored == query
        else -> mathLookupKey(stored)?.let { it == mathLookupKey(query) } ?: (stored == query)
    }

    private fun Map<*, *>.matchesDictionaryValue(other: Map<*, *>, depth: Int): Boolean {
        if (this === other) return true
        if (depth >= MAX_CONTAINER_NESTING || size != other.size) return false
        val stored = matchingDictionaryEntries() ?: return false
        val query = other.matchingDictionaryEntries() ?: return false
        return stored.all { (key, value) ->
            query.containsKey(key) && matchesNestedValue(value, query[key], depth + 1)
        }
    }

    private fun Map<*, *>.matchingDictionaryEntries(): Map<Any?, Any?>? {
        val result = HashMap<Any?, Any?>(size)
        for ((key, value) in this) {
            // Compound keys use their serialized wrappers to retain their Variant type and hash.
            if (key is Map<*, *> || key is List<*>) return null
            val normalized = when (key) {
                is StringName -> key.text
                is ArrayDictionaryKey, is DictionaryVariantKey -> key
                else -> compoundKeySemanticValue(key)
            }
            // A Kotlin map can contain two spellings of one Godot key.
            if (result.containsKey(normalized)) return null
            result[normalized] = value
        }
        return result
    }

    private fun PackedArray.matchesPackedValue(other: PackedArray): Boolean {
        if (variantType != other.variantType || size != other.size) return false
        return when (variantType) {
            VariantType.PACKED_FLOAT32_ARRAY -> indices.all {
                float32KeyBits(this[it] as Double) == float32KeyBits(other[it] as Double)
            }
            VariantType.PACKED_FLOAT64_ARRAY -> indices.all {
                val stored = this[it] as Double
                val query = other[it] as Double
                stored == query || (stored.isNaN() && query.isNaN())
            }
            VariantType.PACKED_VECTOR2_ARRAY, VariantType.PACKED_VECTOR3_ARRAY,
            VariantType.PACKED_VECTOR4_ARRAY, VariantType.PACKED_COLOR_ARRAY -> indices.all {
                mathLookupKey(this[it]) == mathLookupKey(other[it])
            }
            else -> values == other.values
        }
    }

    // Called on the exact binding-owned class after the debugger checks its item budget.
    // The public entries view rebuilds and hashes every element before returning.
    internal fun debugEntries(): Iterable<Map.Entry<Any?, Any?>> = Iterable { snapshot.entries.iterator() }

    override val entries: Set<Map.Entry<Any?, Any?>> get() = snapshot.map { Entry(it.key, it.value) }.toSet()

    private class Entry(override val key: Any?, override val value: Any?) : Map.Entry<Any?, Any?> {
        override fun equals(other: Any?): Boolean =
            other is Map.Entry<*, *> && key == other.key && value == other.value

        override fun hashCode(): Int = (key?.hashCode() ?: 0) xor (value?.hashCode() ?: 0)
    }
}
