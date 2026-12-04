package godot.scripting

import godot.api.NavigationMeshSourceGeometryData3D
import godot.api.Thread
import godot.binding.NodeAccess

private const val MAX_NAV_SOURCE_VERTICES = 4096
private const val MAX_NAV_SOURCE_INDICES = 12288

/**
 * Append indexed triangles in navigation-source coordinates and winding through Godot's append_arrays.
 * Call on the main thread. This stages up to 4,096 vertices and 12,288 local indices per batch.
 * Invalid indices, non-finite Float32 coordinates and triangles with no area after narrowing leave the source unchanged.
 */
fun NavigationMeshSourceGeometryData3D.appendIndexedTriangles(
    vertices: List<Vector3>, triangleIndices: List<Long>,
): Boolean {
    if (!Thread.isMainThread() || !NodeAccess.isClassOf(instanceId, "NavigationMeshSourceGeometryData3D")) return false

    val points = ArrayList<Vector3>()
    val packedVertices = ArrayList<Double>()
    for (vertex in vertices) {
        if (points.size == MAX_NAV_SOURCE_VERTICES) return false
        val point = Vector3(vertex.x.toFloat().toDouble(), vertex.y.toFloat().toDouble(), vertex.z.toFloat().toDouble())
        if (!point.x.isFinite() || !point.y.isFinite() || !point.z.isFinite()) return false
        points.add(point)
        packedVertices.add(point.x)
        packedVertices.add(point.y)
        packedVertices.add(point.z)
    }
    if (points.size < 3) return false

    val packedIndices = ArrayList<Long>()
    for (index in triangleIndices) {
        if (packedIndices.size == MAX_NAV_SOURCE_INDICES || index !in 0 until points.size.toLong()) return false
        packedIndices.add(index)
    }
    if (packedIndices.isEmpty() || packedIndices.size % 3 != 0) return false
    for (index in packedIndices.indices step 3) {
        val origin = points[packedIndices[index].toInt()]
        val first = points[packedIndices[index + 1].toInt()] - origin
        val second = points[packedIndices[index + 2].toInt()] - origin
        if (!hasTriangleArea(first, second)) return false
    }

    appendArrays(packedVertices, packedIndices)
    return true
}

private fun hasTriangleArea(first: Vector3, second: Vector3): Boolean {
    val x = first.y * second.z - first.z * second.y
    val y = first.z * second.x - first.x * second.z
    val z = first.x * second.y - first.y * second.x
    return x != 0.0 || y != 0.0 || z != 0.0
}
