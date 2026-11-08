@file:OptIn(kotlinx.cinterop.ExperimentalForeignApi::class)

package godot.scripting

import godot.gdext.*

/**
 * A Packed Variant in an untyped argument or container, such as a mesh surface's vertex or index array.
 * Generated methods with a declared Packed type already accept ordinary Kotlin lists.
 */
class PackedArray private constructor(internal val type: GDExtensionVariantType, values: List<Any>) {
    internal val values: List<Any> = values.toList()

    companion object {
        fun bytes(values: List<Long>) = PackedArray(GDEXTENSION_VARIANT_TYPE_PACKED_BYTE_ARRAY, values)
        fun int32(values: List<Long>) = PackedArray(GDEXTENSION_VARIANT_TYPE_PACKED_INT32_ARRAY, values)
        fun int64(values: List<Long>) = PackedArray(GDEXTENSION_VARIANT_TYPE_PACKED_INT64_ARRAY, values)
        fun float32(values: List<Double>) = PackedArray(GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT32_ARRAY, values)
        fun float64(values: List<Double>) = PackedArray(GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT64_ARRAY, values)
        fun vector2(values: List<Vector2>) = PackedArray(GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR2_ARRAY, values)
        fun vector3(values: List<Vector3>) = PackedArray(GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR3_ARRAY, values)
        fun vector4(values: List<Vector4>) = PackedArray(GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR4_ARRAY, values)
        fun colors(values: List<Color>) = PackedArray(GDEXTENSION_VARIANT_TYPE_PACKED_COLOR_ARRAY, values)
    }
}
