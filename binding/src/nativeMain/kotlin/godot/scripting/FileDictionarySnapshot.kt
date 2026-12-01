package godot.scripting

import godot.api.VariantType
import godot.binding.DictionaryClasses
import godot.binding.MathKind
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
        // Scalar FLOAT keeps its double precision, but Godot does not distinguish the signs of zero.
        if (value is Double && value == 0.0) return snapshot.values.any { it is Double && it == 0.0 }
        // Compare compound reals at the beta3 engine width, without changing the decoded values.
        val math = mathLookupKey(value) ?: return snapshot.containsValue(value)
        return snapshot.values.any { mathLookupKey(it) == math }
    }

    override val entries: Set<Map.Entry<Any?, Any?>> get() = snapshot.map { Entry(it.key, it.value) }.toSet()

    private class Entry(override val key: Any?, override val value: Any?) : Map.Entry<Any?, Any?> {
        override fun equals(other: Any?): Boolean =
            other is Map.Entry<*, *> && key == other.key && value == other.value

        override fun hashCode(): Int = (key?.hashCode() ?: 0) xor (value?.hashCode() ?: 0)
    }
}
