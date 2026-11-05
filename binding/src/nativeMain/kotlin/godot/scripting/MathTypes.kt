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
