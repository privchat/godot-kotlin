package godot.scripting

// P2-1 — the engine's small value structs as a script declares them. `Vector2` itself lives in Node.kt, where the
// engine-API properties (`position`, `scale`) first needed it; these are the rest of the first batch. Every one is a
// plain Kotlin value: crossing the boundary copies it into the engine's own layout (float32 components for the
// single-precision build this binding requires, int32 for the `i` types, float32 always for Color) and nothing on
// either side keeps a pointer to the other's copy.

/** Engine `Vector2i`: two int32 components. */
data class Vector2i(val x: Int, val y: Int) {
    operator fun plus(other: Vector2i) = Vector2i(x + other.x, y + other.y)
    operator fun minus(other: Vector2i) = Vector2i(x - other.x, y - other.y)
    operator fun times(scale: Int) = Vector2i(x * scale, y * scale)
}

/** Engine `Vector3`: three real_t (float32 here) components, carried as Double on the Kotlin side. */
data class Vector3(val x: Double, val y: Double, val z: Double) {
    operator fun plus(other: Vector3) = Vector3(x + other.x, y + other.y, z + other.z)
    operator fun minus(other: Vector3) = Vector3(x - other.x, y - other.y, z - other.z)
    operator fun times(scale: Double) = Vector3(x * scale, y * scale, z * scale)
    fun dot(other: Vector3): Double = x * other.x + y * other.y + z * other.z
}

/** Engine `Rect2`: a position and a size, four real_t components. */
data class Rect2(val position: Vector2, val size: Vector2) {
    constructor(x: Double, y: Double, width: Double, height: Double) : this(Vector2(x, y), Vector2(width, height))

    val area: Double get() = size.x * size.y
    val end: Vector2 get() = position + size
    fun hasPoint(point: Vector2): Boolean =
        point.x >= position.x && point.y >= position.y && point.x < end.x && point.y < end.y
}

/** Engine `Color`: four float32 channels, RGBA, alpha defaulting to opaque as Godot's own constructor does. */
data class Color(val r: Double, val g: Double, val b: Double, val a: Double = 1.0) {
    fun lerp(to: Color, weight: Double) =
        Color(r + (to.r - r) * weight, g + (to.g - g) * weight, b + (to.b - b) * weight, a + (to.a - a) * weight)
}

// P2-2 — the second batch, same rules. The structured types keep Godot's own member shape (columns, rows, basis +
// origin) and add a flat-component constructor, which is the spelling an `@Export` default is written in and the
// order the engine stores the components in.

/**
 * P2-15 — engine `RID`: an opaque server handle, carried as its 64-bit id. `RID(0)` is the invalid handle, as
 * `RID()` is in GDScript. It owns nothing: the server that issued it decides its lifetime.
 */
data class RID(val id: Long) {
    val isValid: Boolean get() = id != 0L
}

/** P2-7 — engine `NodePath`, carried as its text; the engine parses it when the Variant is built. */
data class NodePath(val path: String) {
    override fun toString(): String = path
}

/** Engine `Vector3i`: three int32 components. */
data class Vector3i(val x: Int, val y: Int, val z: Int) {
    operator fun plus(other: Vector3i) = Vector3i(x + other.x, y + other.y, z + other.z)
}

/** Engine `Vector4`: four real_t components. */
data class Vector4(val x: Double, val y: Double, val z: Double, val w: Double)

/** Engine `Vector4i`: four int32 components. */
data class Vector4i(val x: Int, val y: Int, val z: Int, val w: Int)

/** Engine `Rect2i`: an int32 position and size. */
data class Rect2i(val position: Vector2i, val size: Vector2i) {
    constructor(x: Int, y: Int, width: Int, height: Int) : this(Vector2i(x, y), Vector2i(width, height))

    val area: Int get() = size.x * size.y
}

/** Engine `Quaternion`: x, y, z, w; the identity is `Quaternion(0.0, 0.0, 0.0, 1.0)`. */
data class Quaternion(val x: Double, val y: Double, val z: Double, val w: Double)

/** Engine `Plane`: a normal and the distance `d` along it. */
data class Plane(val normal: Vector3, val d: Double) {
    constructor(a: Double, b: Double, c: Double, d: Double) : this(Vector3(a, b, c), d)

    fun distanceTo(point: Vector3): Double = normal.dot(point) - d
}

/** Engine `AABB`: a position and a size. */
data class AABB(val position: Vector3, val size: Vector3) {
    constructor(x: Double, y: Double, z: Double, width: Double, height: Double, depth: Double) :
        this(Vector3(x, y, z), Vector3(width, height, depth))

    val volume: Double get() = size.x * size.y * size.z
}

/** Engine `Transform2D`: the `x` and `y` axis columns and the `origin`, as Godot stores them. */
data class Transform2D(val x: Vector2, val y: Vector2, val origin: Vector2) {
    constructor(xx: Double, xy: Double, yx: Double, yy: Double, ox: Double, oy: Double) :
        this(Vector2(xx, xy), Vector2(yx, yy), Vector2(ox, oy))

    /** `Transform2D.xform`: `x * p.x + y * p.y + origin`. */
    fun xform(point: Vector2): Vector2 = x * point.x + y * point.y + origin
}

/**
 * Engine `Basis`, as GDScript and C# present it: `x`, `y`, `z` are the three **axis columns** —
 * `Basis(Vector3(1, 0, 0), …)` means the same matrix in all three languages. The engine stores rows
 * (`Basis::rows`, core/math/basis.h:41); the transpose happens once, in the codec, never in user code.
 */
data class Basis(val x: Vector3, val y: Vector3, val z: Vector3) {
    constructor(
        xx: Double, xy: Double, xz: Double,
        yx: Double, yy: Double, yz: Double,
        zx: Double, zy: Double, zz: Double,
    ) : this(Vector3(xx, xy, xz), Vector3(yx, yy, yz), Vector3(zx, zy, zz))

    /** `Basis.xform`: `x * v.x + y * v.y + z * v.z`. */
    fun xform(v: Vector3): Vector3 = x * v.x + y * v.y + z * v.z
}

/** Engine `Transform3D`: a basis and an origin. */
data class Transform3D(val basis: Basis, val origin: Vector3) {
    constructor(
        xx: Double, xy: Double, xz: Double,
        yx: Double, yy: Double, yz: Double,
        zx: Double, zy: Double, zz: Double,
        ox: Double, oy: Double, oz: Double,
    ) : this(Basis(xx, xy, xz, yx, yy, yz, zx, zy, zz), Vector3(ox, oy, oz))

    fun xform(v: Vector3): Vector3 = basis.xform(v) + origin
}

/** Engine `Projection`: four Vector4 columns, as Godot stores them (`Projection::columns`). */
data class Projection(val x: Vector4, val y: Vector4, val z: Vector4, val w: Vector4) {
    constructor(
        xx: Double, xy: Double, xz: Double, xw: Double,
        yx: Double, yy: Double, yz: Double, yw: Double,
        zx: Double, zy: Double, zz: Double, zw: Double,
        wx: Double, wy: Double, wz: Double, ww: Double,
    ) : this(Vector4(xx, xy, xz, xw), Vector4(yx, yy, yz, yw), Vector4(zx, zy, zz, zw), Vector4(wx, wy, wz, ww))
}
