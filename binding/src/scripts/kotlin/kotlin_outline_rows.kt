package test.project

import godot.api.Curve3D
import godot.api.Gradient
import godot.api.NavigationMeshSourceGeometryData2D
import godot.api.Resource
import godot.scripting.Color
import godot.scripting.Export
import godot.scripting.PackedColorArray
import godot.scripting.PackedVector3Array
import godot.scripting.Vector2
import godot.scripting.Vector3

class KotlinOutlineRows : Resource() {
    @Export var outlines: List<List<Vector2>> = listOf()
    @Export var namedRoutes: Map<String, PackedVector3Array> = mapOf()

    @Export var namedPalettes: Map<String, PackedColorArray> = mapOf()

    fun kotlin_state(): String = "script=KotlinOutlineRows"
    fun echo_outlines(values: List<List<Vector2>>): List<List<Vector2>> = values
    fun apply_outlines(target: NavigationMeshSourceGeometryData2D) {
        target.setTraversableOutlines(outlines)
    }

    fun oversized_outlines(): List<List<Vector2>> = listOf(List(257) { Vector2(0.0, 0.0) })

    fun echo_routes(input: Map<String, PackedVector3Array>): Map<String, PackedVector3Array> = input

    fun apply_route(target: Curve3D, name: String): Boolean {
        val route = namedRoutes[name] ?: return false
        target.clearPoints()
        route.values.forEach { target.addPoint(it) }
        return true
    }

    fun overflowing_routes(): Map<String, PackedVector3Array> =
        mapOf("too-wide" to PackedVector3Array(listOf(Vector3(Double.MAX_VALUE, 0.0, 0.0))))

    fun echo_palettes(input: Map<String, PackedColorArray>): Map<String, PackedColorArray> = input

    fun apply_palette(target: Gradient, name: String): Boolean {
        val palette = namedPalettes[name] ?: return false
        if (palette.values.size < 2 || palette.values.size.toLong() != target.getPointCount()) return false
        target.colors = palette.values
        return true
    }

    fun overflowing_palettes(): Map<String, PackedColorArray> =
        mapOf("too-wide" to PackedColorArray(listOf(Color(0.0, Double.MAX_VALUE, 0.0))))
}
