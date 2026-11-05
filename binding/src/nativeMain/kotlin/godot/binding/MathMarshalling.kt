@file:OptIn(ExperimentalForeignApi::class)

package godot.binding

import godot.gdext.*
import godot.scripting.Color
import godot.scripting.Rect2
import godot.scripting.Vector2
import godot.scripting.Vector2i
import godot.scripting.Vector3
import godot.scripting.Vector3i
import godot.scripting.Vector4i
import godot.scripting.Rect2i
import godot.scripting.Quaternion
import godot.scripting.Plane
import godot.scripting.AABB
import godot.scripting.Transform2D
import godot.scripting.Basis
import godot.scripting.Transform3D
import godot.scripting.Projection
import godot.scripting.Vector4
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
    COLOR(GDEXTENSION_VARIANT_TYPE_COLOR, 4, false, "COLOR"),
    // P2-2
    VECTOR3I(GDEXTENSION_VARIANT_TYPE_VECTOR3I, 3, true, "VECTOR3I"),
    VECTOR4(GDEXTENSION_VARIANT_TYPE_VECTOR4, 4, false, "VECTOR4"),
    VECTOR4I(GDEXTENSION_VARIANT_TYPE_VECTOR4I, 4, true, "VECTOR4I"),
    RECT2I(GDEXTENSION_VARIANT_TYPE_RECT2I, 4, true, "RECT2I"),
    QUATERNION(GDEXTENSION_VARIANT_TYPE_QUATERNION, 4, false, "QUATERNION"),
    PLANE(GDEXTENSION_VARIANT_TYPE_PLANE, 4, false, "PLANE"),
    AABB(GDEXTENSION_VARIANT_TYPE_AABB, 6, false, "AABB"),
    TRANSFORM2D(GDEXTENSION_VARIANT_TYPE_TRANSFORM2D, 6, false, "TRANSFORM2D"),
    BASIS(GDEXTENSION_VARIANT_TYPE_BASIS, 9, false, "BASIS"),
    TRANSFORM3D(GDEXTENSION_VARIANT_TYPE_TRANSFORM3D, 12, false, "TRANSFORM3D"),
    PROJECTION(GDEXTENSION_VARIANT_TYPE_PROJECTION, 16, false, "PROJECTION");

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
    is Vector3i -> MathKind.VECTOR3I to value.let { v -> doubleArrayOf(v.x.toDouble(), v.y.toDouble(), v.z.toDouble()) }
    is Vector4 -> MathKind.VECTOR4 to value.let { v -> doubleArrayOf(v.x, v.y, v.z, v.w) }
    is Vector4i -> MathKind.VECTOR4I to value.let { v -> doubleArrayOf(v.x.toDouble(), v.y.toDouble(), v.z.toDouble(), v.w.toDouble()) }
    is Rect2i -> MathKind.RECT2I to value.let { v -> doubleArrayOf(v.position.x.toDouble(), v.position.y.toDouble(), v.size.x.toDouble(), v.size.y.toDouble()) }
    is Quaternion -> MathKind.QUATERNION to value.let { v -> doubleArrayOf(v.x, v.y, v.z, v.w) }
    is Plane -> MathKind.PLANE to value.let { v -> doubleArrayOf(v.normal.x, v.normal.y, v.normal.z, v.d) }
    is AABB -> MathKind.AABB to value.let { v -> doubleArrayOf(v.position.x, v.position.y, v.position.z, v.size.x, v.size.y, v.size.z) }
    is Transform2D -> MathKind.TRANSFORM2D to value.let { v -> doubleArrayOf(v.x.x, v.x.y, v.y.x, v.y.y, v.origin.x, v.origin.y) }
    is Basis -> MathKind.BASIS to basisRows(value)
    is Transform3D -> MathKind.TRANSFORM3D to (basisRows(value.basis) + doubleArrayOf(value.origin.x, value.origin.y, value.origin.z))
    is Projection -> MathKind.PROJECTION to value.let { v -> doubleArrayOf(v.x.x, v.x.y, v.x.z, v.x.w, v.y.x, v.y.y, v.y.z, v.y.w, v.z.x, v.z.y, v.z.z, v.z.w, v.w.x, v.w.y, v.w.z, v.w.w) }
    else -> null
}

internal fun DoubleArray.toVector2() = Vector2(this[0], this[1])
internal fun DoubleArray.toVector2i() = Vector2i(this[0].toInt(), this[1].toInt())
internal fun DoubleArray.toVector3() = Vector3(this[0], this[1], this[2])
internal fun DoubleArray.toRect2() = Rect2(this[0], this[1], this[2], this[3])
internal fun DoubleArray.toColor() = Color(this[0], this[1], this[2], this[3])
internal fun DoubleArray.toVector3i() = this.let { c -> Vector3i(c[0].toInt(), c[1].toInt(), c[2].toInt()) }
internal fun DoubleArray.toVector4() = this.let { c -> Vector4(c[0], c[1], c[2], c[3]) }
internal fun DoubleArray.toVector4i() = this.let { c -> Vector4i(c[0].toInt(), c[1].toInt(), c[2].toInt(), c[3].toInt()) }
internal fun DoubleArray.toRect2i() = this.let { c -> Rect2i(c[0].toInt(), c[1].toInt(), c[2].toInt(), c[3].toInt()) }
internal fun DoubleArray.toQuaternion() = this.let { c -> Quaternion(c[0], c[1], c[2], c[3]) }
internal fun DoubleArray.toPlane() = this.let { c -> Plane(c[0], c[1], c[2], c[3]) }
internal fun DoubleArray.toAABB() = this.let { c -> AABB(c[0], c[1], c[2], c[3], c[4], c[5]) }
internal fun DoubleArray.toTransform2D() = this.let { c -> Transform2D(c[0], c[1], c[2], c[3], c[4], c[5]) }
internal fun DoubleArray.toBasis() = basisFromRows(this, 0)
internal fun DoubleArray.toTransform3D() = Transform3D(basisFromRows(this, 0), Vector3(this[9], this[10], this[11]))
internal fun DoubleArray.toProjection() = this.let { c -> Projection(Vector4(c[0], c[1], c[2], c[3]), Vector4(c[4], c[5], c[6], c[7]), Vector4(c[8], c[9], c[10], c[11]), Vector4(c[12], c[13], c[14], c[15])) }

/**
 * `Basis::rows` in row-major order from a column-presented [Basis]: row r is (x[r], y[r], z[r]). The engine's own
 * `Basis(Vector3 x, Vector3 y, Vector3 z)` constructor does exactly this (`set_columns`), so a Kotlin `Basis` and a
 * GDScript `Basis` built from the same three vectors are the same matrix.
 */
internal fun basisRows(b: Basis): DoubleArray =
    doubleArrayOf(b.x.x, b.y.x, b.z.x, b.x.y, b.y.y, b.z.y, b.x.z, b.y.z, b.z.z)

internal fun basisFromRows(c: DoubleArray, at: Int): Basis = Basis(
    Vector3(c[at], c[at + 3], c[at + 6]),
    Vector3(c[at + 1], c[at + 4], c[at + 7]),
    Vector3(c[at + 2], c[at + 5], c[at + 8]),
)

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

internal class Vector3iValue(val value: Vector3i) : MathPropValue(MathKind.VECTOR3I) {
    override fun components() = mathComponents(value)!!.second
}

internal class Vector4Value(val value: Vector4) : MathPropValue(MathKind.VECTOR4) {
    override fun components() = mathComponents(value)!!.second
}

internal class Vector4iValue(val value: Vector4i) : MathPropValue(MathKind.VECTOR4I) {
    override fun components() = mathComponents(value)!!.second
}

internal class Rect2iValue(val value: Rect2i) : MathPropValue(MathKind.RECT2I) {
    override fun components() = mathComponents(value)!!.second
}

internal class QuaternionValue(val value: Quaternion) : MathPropValue(MathKind.QUATERNION) {
    override fun components() = mathComponents(value)!!.second
}

internal class PlaneValue(val value: Plane) : MathPropValue(MathKind.PLANE) {
    override fun components() = mathComponents(value)!!.second
}

internal class AABBValue(val value: AABB) : MathPropValue(MathKind.AABB) {
    override fun components() = mathComponents(value)!!.second
}

internal class Transform2DValue(val value: Transform2D) : MathPropValue(MathKind.TRANSFORM2D) {
    override fun components() = mathComponents(value)!!.second
}

internal class BasisValue(val value: Basis) : MathPropValue(MathKind.BASIS) {
    override fun components() = mathComponents(value)!!.second
}

internal class Transform3DValue(val value: Transform3D) : MathPropValue(MathKind.TRANSFORM3D) {
    override fun components() = mathComponents(value)!!.second
}

internal class ProjectionValue(val value: Projection) : MathPropValue(MathKind.PROJECTION) {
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
        MathKind.VECTOR3I -> Vector3iValue(components.toVector3i())
        MathKind.VECTOR4 -> Vector4Value(components.toVector4())
        MathKind.VECTOR4I -> Vector4iValue(components.toVector4i())
        MathKind.RECT2I -> Rect2iValue(components.toRect2i())
        MathKind.QUATERNION -> QuaternionValue(components.toQuaternion())
        MathKind.PLANE -> PlaneValue(components.toPlane())
        MathKind.AABB -> AABBValue(components.toAABB())
        MathKind.TRANSFORM2D -> Transform2DValue(components.toTransform2D())
        MathKind.BASIS -> BasisValue(components.toBasis())
        MathKind.TRANSFORM3D -> Transform3DValue(components.toTransform3D())
        MathKind.PROJECTION -> ProjectionValue(components.toProjection())
    }
}

/** Public-API access to the internal decoders, for `SignalArgs` (same module, kept out of the public surface). */
internal object MathMarshallingAccess {
    fun DoubleArray.asVector3i(): Vector3i = toVector3i()
    fun DoubleArray.asVector4(): Vector4 = toVector4()
    fun DoubleArray.asVector4i(): Vector4i = toVector4i()
    fun DoubleArray.asRect2i(): Rect2i = toRect2i()
    fun DoubleArray.asQuaternion(): Quaternion = toQuaternion()
    fun DoubleArray.asPlane(): Plane = toPlane()
    fun DoubleArray.asAABB(): AABB = toAABB()
    fun DoubleArray.asTransform2D(): Transform2D = toTransform2D()
    fun DoubleArray.asBasis(): Basis = toBasis()
    fun DoubleArray.asTransform3D(): Transform3D = toTransform3D()
    fun DoubleArray.asProjection(): Projection = toProjection()
}

/** P2-4 — a math value as the `SArg` a generated engine call writes. */
internal fun mathSArg(value: Any): SArg = mathComponents(value)?.let { (kind, components) -> SArg.Math(kind, components) }
    ?: error("${value::class.simpleName} is not a math struct")

/** P2-4 — the Kotlin value of one kind, from its components. */
internal fun mathValue(kind: MathKind, c: DoubleArray): Any = when (kind) {
    MathKind.VECTOR2 -> c.toVector2()
    MathKind.VECTOR2I -> c.toVector2i()
    MathKind.VECTOR3 -> c.toVector3()
    MathKind.RECT2 -> c.toRect2()
    MathKind.COLOR -> c.toColor()
    MathKind.VECTOR3I -> c.toVector3i()
    MathKind.VECTOR4 -> c.toVector4()
    MathKind.VECTOR4I -> c.toVector4i()
    MathKind.RECT2I -> c.toRect2i()
    MathKind.QUATERNION -> c.toQuaternion()
    MathKind.PLANE -> c.toPlane()
    MathKind.AABB -> c.toAABB()
    MathKind.TRANSFORM2D -> c.toTransform2D()
    MathKind.BASIS -> c.toBasis()
    MathKind.TRANSFORM3D -> c.toTransform3D()
    MathKind.PROJECTION -> c.toProjection()
}
