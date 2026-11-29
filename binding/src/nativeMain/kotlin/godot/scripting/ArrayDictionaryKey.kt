package godot.scripting

import godot.api.VariantType

internal const val MAX_ARRAY_KEY_DEPTH = 4
internal const val MAX_ARRAY_KEY_ELEMENTS = 256

/** An ordered, detached Array key for serialized Variant dictionaries. */
class ArrayDictionaryKey(elements: List<Any?>, val elementType: VariantType = VariantType.NIL) {
    private val snapshot: List<Any?>
    val elements: List<Any?> get() = snapshot.toList()

    internal val depth: Int
    internal val sizeWithChildren: Int
    private val comparable: List<Any?>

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
                is PackedArrayKey -> value.variantType
                is ArrayDictionaryKey -> VariantType.ARRAY
                else -> error("Unsupported Array dictionary key element")
            }
            require(elementType == VariantType.NIL || kind == elementType) {
                "Array dictionary key element does not match its builtin type"
            }
            count += 1 + when (value) {
                is PackedArrayKey -> value.array.size
                is ArrayDictionaryKey -> value.sizeWithChildren
                else -> 0
            }
            if (value is ArrayDictionaryKey) maxDepth = maxOf(maxDepth, 1 + value.depth)
            require(count <= MAX_ARRAY_KEY_ELEMENTS && maxDepth <= MAX_ARRAY_KEY_DEPTH) {
                "Array dictionary key exceeds its element or nesting limit"
            }
            value
        }
        depth = maxDepth
        sizeWithChildren = count
        comparable = snapshot.map { if (it is Double && it == 0.0) 0.0 else it }
    }

    // Engine Array keys compare ordered Variant contents. Typed metadata affects the wire, not equality.
    override fun equals(other: Any?): Boolean = other is ArrayDictionaryKey && comparable == other.comparable

    override fun hashCode(): Int = comparable.hashCode()
}

internal fun supportsArrayKeyElementType(type: VariantType): Boolean = when (type) {
    VariantType.NIL, VariantType.BOOL, VariantType.INT, VariantType.FLOAT, VariantType.STRING, VariantType.STRING_NAME,
    VariantType.ARRAY, VariantType.PACKED_BYTE_ARRAY, VariantType.PACKED_INT32_ARRAY, VariantType.PACKED_INT64_ARRAY,
    VariantType.PACKED_FLOAT32_ARRAY, VariantType.PACKED_FLOAT64_ARRAY, VariantType.PACKED_STRING_ARRAY,
    VariantType.PACKED_VECTOR2_ARRAY, VariantType.PACKED_VECTOR3_ARRAY, VariantType.PACKED_VECTOR4_ARRAY,
    VariantType.PACKED_COLOR_ARRAY -> true
    else -> false
}
