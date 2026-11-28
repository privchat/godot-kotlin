package test.project

import godot.api.Curve2D
import godot.api.Resource
import godot.scripting.Export
import godot.scripting.PackedVector2Array
import godot.scripting.Vector2

class KotlinNamedPaths2D : Resource() {
    @Export var namedPaths: Map<String, PackedVector2Array> = mapOf()

    fun echo_paths(input: Map<String, PackedVector2Array>): Map<String, PackedVector2Array> = input

    fun apply_path(curve: Curve2D, name: String): Boolean {
        val path = namedPaths[name] ?: return false
        curve.clearPoints()
        path.values.forEach { curve.addPoint(it) }
        return true
    }

    fun overflowing_paths(): Map<String, PackedVector2Array> =
        mapOf("too-wide" to PackedVector2Array(listOf(Vector2(Double.MAX_VALUE, 0.0))))
}
