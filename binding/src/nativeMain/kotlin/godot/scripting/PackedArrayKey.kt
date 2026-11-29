package godot.scripting

import godot.api.VariantType
import godot.binding.mathComponents

/** A serialized Dictionary key. Its Packed Variant type and ordered contents are both part of its identity. */
class PackedArrayKey internal constructor(val array: PackedArray) {
    val variantType: VariantType get() = array.variantType

    private val contents: List<Any> = when (variantType) {
        VariantType.PACKED_BYTE_ARRAY -> array.values.also { values ->
            require(values.all { it as Long in 0L..255L }) { "PackedByteArray key elements must be bytes" }
        }
        VariantType.PACKED_INT32_ARRAY -> array.values.also { values ->
            require(values.all { it as Long in Int.MIN_VALUE.toLong()..Int.MAX_VALUE.toLong() }) {
                "PackedInt32Array key elements must be 32-bit integers"
            }
        }
        VariantType.PACKED_FLOAT32_ARRAY -> array.values.map { float32KeyBits(it as Double) }
        VariantType.PACKED_FLOAT64_ARRAY -> array.values.map {
            val value = it as Double
            if (value == 0.0) 0L else value.toBits()
        }
        VariantType.PACKED_VECTOR2_ARRAY, VariantType.PACKED_VECTOR3_ARRAY, VariantType.PACKED_VECTOR4_ARRAY,
        VariantType.PACKED_COLOR_ARRAY -> array.values.map { element ->
            requireNotNull(mathComponents(element)).second.map(::float32KeyBits)
        }
        else -> array.values
    }

    override fun equals(other: Any?): Boolean =
        other is PackedArrayKey && variantType == other.variantType && contents == other.contents

    override fun hashCode(): Int = 31 * variantType.hashCode() + contents.hashCode()
}

internal fun float32KeyBits(value: Double): Int {
    val narrowed = value.toFloat()
    return if (narrowed == 0.0f) 0 else narrowed.toBits()
}
