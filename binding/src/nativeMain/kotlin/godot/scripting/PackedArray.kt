@file:OptIn(kotlinx.cinterop.ExperimentalForeignApi::class)

package godot.scripting

import godot.api.VariantType
import godot.gdext.*

/**
 * A Packed Variant in an untyped argument or container, such as a mesh surface's vertex or index array.
 * File and peer Variant reads return an independent read-only list with its original [variantType].
 * Generated methods with a declared Packed type accept ordinary Kotlin lists.
 */
class PackedArray private constructor(internal val type: GDExtensionVariantType, values: List<Any>) : AbstractList<Any>() {
    internal val values: List<Any> = values.toList()
    val variantType: VariantType get() = VariantType(type.toLong())

    override val size: Int get() = values.size

    override fun get(index: Int): Any = values[index]

    fun asDictionaryKey(): PackedArrayKey = PackedArrayKey(this)

    companion object {
        internal fun snapshot(type: GDExtensionVariantType, values: List<Any>): PackedArray = PackedArray(type, values)

        fun bytes(values: List<Long>) = PackedArray(GDEXTENSION_VARIANT_TYPE_PACKED_BYTE_ARRAY, values)
        fun int32(values: List<Long>) = PackedArray(GDEXTENSION_VARIANT_TYPE_PACKED_INT32_ARRAY, values)
        fun int64(values: List<Long>) = PackedArray(GDEXTENSION_VARIANT_TYPE_PACKED_INT64_ARRAY, values)
        fun float32(values: List<Double>) = PackedArray(GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT32_ARRAY, values)
        fun float64(values: List<Double>) = PackedArray(GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT64_ARRAY, values)
        fun strings(values: List<String>) = PackedArray(GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY, values)
        fun vector2(values: List<Vector2>) = PackedArray(GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR2_ARRAY, values)
        fun vector3(values: List<Vector3>) = PackedArray(GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR3_ARRAY, values)
        fun vector4(values: List<Vector4>) = PackedArray(GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR4_ARRAY, values)
        fun colors(values: List<Color>) = PackedArray(GDEXTENSION_VARIANT_TYPE_PACKED_COLOR_ARRAY, values)
    }
}
