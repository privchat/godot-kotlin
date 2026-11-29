@file:OptIn(kotlinx.cinterop.ExperimentalForeignApi::class)

package godot.scripting

import godot.api.VariantType
import godot.binding.MathKind
import godot.binding.mathComponents
import godot.binding.hashArrayDictionaryKey
import godot.binding.encodeCompoundKeyObject
import godot.binding.validCompoundSignal
import godot.binding.normalizeCompoundNodePath

internal const val MAX_ARRAY_KEY_DEPTH = 4
internal const val MAX_ARRAY_KEY_ELEMENTS = 256

/**
 * An ordered, detached Array key for serialized Variant dictionaries.
 * Construct keys containing DictionaryVariantKey or NodePath on the engine thread for hashing or normalization.
 */
class ArrayDictionaryKey private constructor(
    elements: List<Any?>,
    val elementType: VariantType,
    storedHash: Long?,
    decoded: Boolean,
    val elementClassName: String = "",
    val elementScript: RefCounted? = null,
) {
    constructor(elements: List<Any?>, elementType: VariantType = VariantType.NIL) : this(elements, elementType, null, false)
    private val snapshot: List<Any?>
    val elements: List<Any?> get() = snapshot.toList()

    internal val depth: Int
    internal val sizeWithChildren: Int
    internal val semanticElements: List<Any?>
    internal val containsDictionary: Boolean
    private val engineHash: Long?

    init {
        require(elements.size <= MAX_ARRAY_KEY_ELEMENTS && supportsArrayKeyElementType(elementType)) {
            "Unsupported Array dictionary key size or element type"
        }
        var count = 0
        var maxDepth = 1
        snapshot = elements.map { candidate ->
            val value = when (candidate) {
                is Byte, is Short, is Int -> (candidate as Number).toLong()
                is Float -> candidate.toDouble()
                is PackedArray -> candidate.asDictionaryKey()
                is NodePath -> if (decoded) candidate else normalizeCompoundNodePath(candidate)
                else -> candidate
            }
            val kind = when (value) {
                null -> VariantType.NIL
                is Boolean -> VariantType.BOOL
                is Long -> VariantType.INT
                is Double -> {
                    require(!value.isNaN()) { "Godot does not equate scalar NaNs in separately built Array keys" }
                    VariantType.FLOAT
                }
                is String -> VariantType.STRING
                is StringName -> VariantType.STRING_NAME
                is NodePath -> VariantType.NODE_PATH
                is RID -> VariantType.RID
                is GodotSignal -> {
                    require(validCompoundSignal(value)) { "Compound key Signal requires a live source or the empty Signal" }
                    VariantType.SIGNAL
                }
                is GodotObject -> {
                    encodeCompoundKeyObject(value)
                    VariantType.OBJECT
                }
                EmptyCallable -> VariantType.CALLABLE
                is PackedArrayKey -> value.variantType
                is ArrayDictionaryKey -> VariantType.ARRAY
                is DictionaryVariantKey -> VariantType.DICTIONARY
                else -> compoundMathType(value) ?: error("Unsupported Array dictionary key element")
            }
            require(elementType == VariantType.NIL || kind == elementType || (kind == VariantType.NIL && elementType == VariantType.OBJECT)) {
                "Array dictionary key element does not match its builtin type"
            }
            count += 1 + when (value) {
                is PackedArrayKey -> value.array.size
                is ArrayDictionaryKey -> value.sizeWithChildren
                is DictionaryVariantKey -> value.sizeWithChildren
                else -> 0
            }
            when (value) {
                is ArrayDictionaryKey -> maxDepth = maxOf(maxDepth, 1 + value.depth)
                is DictionaryVariantKey -> maxDepth = maxOf(maxDepth, 1 + value.depth)
            }
            require(count <= MAX_ARRAY_KEY_ELEMENTS && maxDepth <= MAX_ARRAY_KEY_DEPTH) {
                "Array dictionary key exceeds its element or nesting limit"
            }
            value
        }
        depth = maxDepth
        sizeWithChildren = count
        semanticElements = snapshot.map(::compoundKeySemanticValue)
        containsDictionary = snapshot.any { it is DictionaryVariantKey || it is ArrayDictionaryKey && it.containsDictionary }
        engineHash = if (containsDictionary) storedHash ?: hashArrayDictionaryKey(this) else null
    }

    // Typed metadata affects only the wire. Nested Dictionaries contribute ordered hashes but compare by mapping.
    override fun equals(other: Any?): Boolean =
        other is ArrayDictionaryKey && engineHash == other.engineHash && semanticElements == other.semanticElements

    override fun hashCode(): Int = engineHash?.toInt() ?: semanticElements.hashCode()

    companion object {
        internal fun snapshot(elements: List<Any?>, elementType: VariantType, engineHash: Long?,
                              className: String, script: RefCounted?): ArrayDictionaryKey =
            ArrayDictionaryKey(elements, elementType, engineHash, true, className, script)
    }
}

private data class ObjectKeyIdentity(val id: Long)

internal fun compoundKeySemanticValue(value: Any?): Any? = when (value) {
    is GodotObject -> ObjectKeyIdentity(value.instanceId)
    is ArrayDictionaryKey -> value.semanticElements
    is DictionaryVariantKey -> value.semanticMapping
    is Double -> if (value == 0.0) 0.0 else value
    else -> mathComponents(value)?.let { (kind, parts) ->
        if (kind.integer) value else CompoundMathKey(kind, parts.map(::float32KeyBits))
    } ?: value
}

private data class CompoundMathKey(val kind: MathKind, val components: List<Int>)

internal fun compoundMathType(value: Any?): VariantType? = mathComponents(value)?.first?.let { VariantType(it.variantType.toLong()) }

internal fun supportsArrayKeyElementType(type: VariantType): Boolean = when (type) {
    VariantType.NIL, VariantType.OBJECT, VariantType.BOOL, VariantType.INT, VariantType.FLOAT, VariantType.STRING, VariantType.STRING_NAME,
    VariantType.NODE_PATH, VariantType.RID, VariantType.ARRAY, VariantType.DICTIONARY, VariantType.PACKED_BYTE_ARRAY, VariantType.PACKED_INT32_ARRAY, VariantType.PACKED_INT64_ARRAY,
    VariantType.PACKED_FLOAT32_ARRAY, VariantType.PACKED_FLOAT64_ARRAY, VariantType.PACKED_STRING_ARRAY,
    VariantType.PACKED_VECTOR2_ARRAY, VariantType.PACKED_VECTOR3_ARRAY, VariantType.PACKED_VECTOR4_ARRAY,
    VariantType.PACKED_COLOR_ARRAY -> true
    VariantType.SIGNAL -> true
    // Only the empty Callable is supported. The engine does not serialize a Callable target.
    VariantType.CALLABLE -> true
    else -> MathKind.entries.any { it.variantType.toLong() == type.value }
}
