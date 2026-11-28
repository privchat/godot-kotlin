package test.project

import godot.api.Curve3D
import godot.api.NavigationMeshSourceGeometryData2D
import godot.api.Resource
import godot.scripting.Export
import godot.scripting.PackedVector3Array
import godot.scripting.Vector2
import godot.scripting.Vector3

class KotlinOutlineRows : Resource() {
    @Export var outlines: List<List<Vector2>> = listOf()
    @Export var namedRoutes: Map<String, PackedVector3Array> = mapOf()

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

}
