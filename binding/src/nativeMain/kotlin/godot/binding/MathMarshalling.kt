@file:OptIn(ExperimentalForeignApi::class)

package godot.binding

import godot.gdext.*
import godot.scripting.Color
import godot.scripting.Rect2
import godot.scripting.Vector2
import godot.scripting.Vector2i
import godot.scripting.Vector3
import kotlinx.cinterop.*

/**
 * P2-1 — the one codec every boundary channel uses for the engine's small value structs.
 *
 * `variant_get_ptr_to_type_constructor(T)` / `..._from_type_constructor(T)` copy between a Variant and the struct's
 * own memory, and for these five the struct is a flat run of components: `Vector2`/`Vector3`/`Rect2` are real_t —
 * float32 in the single-precision build `Entry.kt` refuses to register against anything else — `Vector2i` is two
 * int32, and `Color` is four float32 in every build (core/math/color.h, `float components[4]`). So a kind is a
 * Variant type, a component count and which of the two encodings it uses, and the method parameters, the returns,
 * the exported properties and the signal arguments all read and write through [readMath]/[writeMath] — one width
 * table instead of four that could drift.
 *
 * Components travel as Double on the Kotlin side; the float32 kinds round on the way in, exactly as GDScript's own
 * Vector2 does when it is built from a 64-bit float literal.
 */
internal enum class MathKind(val variantType: GDExtensionVariantType, val components: Int, val integer: Boolean, val label: String) {
    VECTOR2(GDEXTENSION_VARIANT_TYPE_VECTOR2, 2, false, "VECTOR2"),
    VECTOR2I(GDEXTENSION_VARIANT_TYPE_VECTOR2I, 2, true, "VECTOR2I"),
    VECTOR3(GDEXTENSION_VARIANT_TYPE_VECTOR3, 3, false, "VECTOR3"),
    RECT2(GDEXTENSION_VARIANT_TYPE_RECT2, 4, false, "RECT2"),
    COLOR(GDEXTENSION_VARIANT_TYPE_COLOR, 4, false, "COLOR");

    companion object {
        fun of(type: GDExtensionVariantType): MathKind? = entries.firstOrNull { it.variantType == type }
    }
}

/** The components of [slot] when it holds exactly [kind], or null — no conversion between kinds is attempted. */
internal fun readMath(slot: GDExtensionConstVariantPtr?, kind: MathKind): DoubleArray? {
    if (slot == null || variantTypeOf(slot) != kind.variantType) return null
    val toType = Gd.variantToTypeConstructor?.invoke(kind.variantType) ?: return null
    return memScoped {
        if (kind.integer) {
            val out = allocArray<IntVar>(kind.components)
            toType.invoke(out, slot)
            DoubleArray(kind.components) { out[it].toDouble() }
        } else {
            val out = allocArray<FloatVar>(kind.components)
            toType.invoke(out, slot)
            DoubleArray(kind.components) { out[it].toDouble() }
        }
    }
}

/** Writes [components] as a [kind] Variant into [slot] (a live NIL or an uninitialised slot the caller owns). */
internal fun writeMath(slot: GDExtensionVariantPtr?, kind: MathKind, components: DoubleArray): Boolean {
    if (slot == null || components.size != kind.components) return false
    val fromType = Gd.variantFromTypeConstructor?.invoke(kind.variantType) ?: return false
    memScoped {
        if (kind.integer) {
            val data = allocArray<IntVar>(kind.components)
            for (index in components.indices) data[index] = components[index].toInt()
            fromType.invoke(slot, data)
        } else {
            val data = allocArray<FloatVar>(kind.components)
            for (index in components.indices) data[index] = components[index].toFloat()
            fromType.invoke(slot, data)
        }
    }
    return true
}

/** A Kotlin math value as its kind and components, or null for anything else. */
internal fun mathComponents(value: Any?): Pair<MathKind, DoubleArray>? = when (value) {
    is Vector2 -> MathKind.VECTOR2 to doubleArrayOf(value.x, value.y)
    is Vector2i -> MathKind.VECTOR2I to doubleArrayOf(value.x.toDouble(), value.y.toDouble())
    is Vector3 -> MathKind.VECTOR3 to doubleArrayOf(value.x, value.y, value.z)
    is Rect2 -> MathKind.RECT2 to doubleArrayOf(value.position.x, value.position.y, value.size.x, value.size.y)
    is Color -> MathKind.COLOR to doubleArrayOf(value.r, value.g, value.b, value.a)
    else -> null
}

internal fun DoubleArray.toVector2() = Vector2(this[0], this[1])
internal fun DoubleArray.toVector2i() = Vector2i(this[0].toInt(), this[1].toInt())
internal fun DoubleArray.toVector3() = Vector3(this[0], this[1], this[2])
internal fun DoubleArray.toRect2() = Rect2(this[0], this[1], this[2], this[3])
internal fun DoubleArray.toColor() = Color(this[0], this[1], this[2], this[3])

/** The exported-property value classes the generated accessors name, one per kind so the field stays typed. */
internal abstract class MathPropValue(val kind: MathKind) : PropValue(kind.variantType) {
    abstract fun components(): DoubleArray
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean = writeMath(slot, kind, components())
}

internal class Vector2Value(val value: Vector2) : MathPropValue(MathKind.VECTOR2) {
    override fun components() = mathComponents(value)!!.second
}

internal class Vector2iValue(val value: Vector2i) : MathPropValue(MathKind.VECTOR2I) {
    override fun components() = mathComponents(value)!!.second
}

internal class Vector3Value(val value: Vector3) : MathPropValue(MathKind.VECTOR3) {
    override fun components() = mathComponents(value)!!.second
}

internal class Rect2Value(val value: Rect2) : MathPropValue(MathKind.RECT2) {
    override fun components() = mathComponents(value)!!.second
}

internal class ColorValue(val value: Color) : MathPropValue(MathKind.COLOR) {
    override fun components() = mathComponents(value)!!.second
}

/** The property-channel read of one kind (see [readPropValue]). */
internal fun readMathPropValue(slot: GDExtensionConstVariantPtr?, kind: MathKind): PropValue? {
    val components = readMath(slot, kind) ?: return null
    return when (kind) {
        MathKind.VECTOR2 -> Vector2Value(components.toVector2())
        MathKind.VECTOR2I -> Vector2iValue(components.toVector2i())
        MathKind.VECTOR3 -> Vector3Value(components.toVector3())
        MathKind.RECT2 -> Rect2Value(components.toRect2())
        MathKind.COLOR -> ColorValue(components.toColor())
    }
}
