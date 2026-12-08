package test.project

import godot.api.NavigationMeshSourceGeometryData3D
import godot.scripting.Node
import godot.scripting.Vector3
import godot.scripting.appendIndexedTriangles

class KotlinNavIndexedSource : Node() {
    fun append_tile(source: NavigationMeshSourceGeometryData3D, left: Double): Boolean =
        source.appendIndexedTriangles(quad(left), listOf(0L, 2L, 1L, 0L, 3L, 2L))

    fun reject_invalid(source: NavigationMeshSourceGeometryData3D): Boolean {
        val points = quad(0.0)
        val indices = listOf(0L, 2L, 1L)
        val collapsed = listOf(Vector3(16_777_216.0, 0.0, 0.0),
            Vector3(16_777_217.0, 0.0, 0.0), Vector3(16_777_216.0, 0.0, 2.0))
        return !source.appendIndexedTriangles(emptyList(), indices) &&
            !source.appendIndexedTriangles(points, listOf(0L, 2L)) &&
            !source.appendIndexedTriangles(points, listOf(0L, 2L, 1L, 0L, 1L, 4L)) &&
            !source.appendIndexedTriangles(points, listOf(0L, 2L, 1L shl 32)) &&
            !source.appendIndexedTriangles(points + Vector3(Double.MAX_VALUE, 0.0, 0.0), indices) &&
            !source.appendIndexedTriangles(collapsed, indices) &&
            !source.appendIndexedTriangles(List(4097) { points[0] }, indices) &&
            !source.appendIndexedTriangles(points, List(12291) { indices[it % 3] })
    }

    private fun quad(left: Double): List<Vector3> =
        listOf(Vector3(left, 0.0, 0.0), Vector3(left + 4, 0.0, 0.0),
            Vector3(left + 4, 0.0, 4.0), Vector3(left, 0.0, 4.0))
}
