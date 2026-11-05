@file:OptIn(ExperimentalForeignApi::class)

package godot.binding

import godot.gdext.*
import kotlinx.cinterop.*

/**
 * P2-7 — the engine's Packed arrays and `NodePath`, for generated engine calls.
 *
 * Both directions go through Variants the engine itself converts, so no Packed memory layout is assumed here:
 *  * **in** — the elements are written as an ordinary `Array` Variant (the container writer every List parameter
 *    already uses, math elements through the P2-1 codec) and `variant_construct(PACKED_X, [array])` builds the
 *    Packed array from it, which is the engine's own `PackedXArray(Array)` constructor;
 *  * **out** — a returned Packed array is walked with `variant_get_indexed` exactly like an `Array`
 *    ([walkIndexed]), each element read by the same rule a container element is.
 * A `NodePath` crosses as its text: `variant_construct(NODE_PATH, [String])` in, `variant_stringify` out.
 */
internal val packedTypes = setOf(
    GDEXTENSION_VARIANT_TYPE_PACKED_BYTE_ARRAY, GDEXTENSION_VARIANT_TYPE_PACKED_INT32_ARRAY,
    GDEXTENSION_VARIANT_TYPE_PACKED_INT64_ARRAY, GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT32_ARRAY,
    GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT64_ARRAY, GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY,
    GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR2_ARRAY, GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR3_ARRAY,
    GDEXTENSION_VARIANT_TYPE_PACKED_COLOR_ARRAY, GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR4_ARRAY,
)

/** One constructor call `T(source)`, into an empty [dest] slot. True only when the engine reports OK. */
private fun constructFrom(type: GDExtensionVariantType, dest: VariantSlot, source: GDExtensionConstVariantPtr): Boolean {
    val construct = Gd.variantConstruct ?: return false
    memScoped {
        val arguments = allocArray<GDExtensionConstVariantPtrVar>(1).also { it[0] = source }
        val error = alloc<GDExtensionCallError>()
        error.error = GDEXTENSION_CALL_ERROR_INVALID_METHOD
        construct.invoke(type, dest.pointer, arguments, 1, error.ptr)
        dest.markConstructed()
        return error.error == GDEXTENSION_CALL_OK
    }
}

/** A Packed array Variant of [type] holding [items], or null (nothing left constructed) when an element cannot be written. */
internal fun buildPacked(mem: MemScope, type: GDExtensionVariantType, items: List<CValue>): VariantSlot? {
    val array = CValue.Items(items).build(mem) ?: return null
    val slot = VariantSlot.raw(mem)
    val ok = constructFrom(type, slot, array.pointer)
    array.destroy()
    if (!ok) {
        slot.destroy()
        return null
    }
    return slot
}

/** A `NodePath` Variant from its text. */
internal fun buildNodePath(mem: MemScope, path: String): VariantSlot? {
    val text = VariantSlot.raw(mem)
    if (!variantWriteString(text.pointer, path)) return null
    text.markConstructed()
    val slot = VariantSlot.raw(mem)
    val ok = constructFrom(GDEXTENSION_VARIANT_TYPE_NODE_PATH, slot, text.pointer)
    text.destroy()
    if (!ok) {
        slot.destroy()
        return null
    }
    return slot
}

/** The `SArg` a generated call writes for a List parameter declared as a Packed array. */
internal fun packedSArg(type: GDExtensionVariantType, values: List<Any>): SArg =
    SArg.Packed(type, values.map { value ->
        when (value) {
            is Long -> CValue.Number(value)
            is Double -> CValue.Decimal(value)
            is String -> CValue.Text(value)
            else -> mathComponents(value)?.let { CValue.Prop(mathPropOf(it.first, it.second)) }
                ?: error("${value::class.simpleName} cannot be a Packed array element")
        }
    })

/** A math struct as the property value class that writes it. */
internal fun mathPropOf(kind: MathKind, components: DoubleArray): PropValue = object : MathPropValue(kind) {
    override fun components() = components
}

/** The `SArg` a generated call writes for a `NodePath` parameter. */
internal fun nodePathSArg(path: godot.scripting.NodePath): SArg = SArg.Path(path.path)
