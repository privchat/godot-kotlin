package test.project

import godot.api.Curve
import godot.api.Curve2D
import godot.api.Curve3D
import godot.api.Line2D
import godot.api.Polygon2D
import godot.api.Resource
import godot.scripting.Export
import godot.scripting.PackedVector2Array
import godot.scripting.Vector2
import godot.scripting.Vector3

class KotlinNamedPaths2D : Resource() {
    @Export var namedPaths: Map<String, PackedVector2Array> = mapOf()

    fun echo_paths(input: Map<String, PackedVector2Array>): Map<String, PackedVector2Array> = input

    fun apply_path(curve: Curve2D, name: String): Boolean {
        val path = namedPaths[name] ?: return false
        curve.clearPoints()
        path.values.forEach { curve.addPoint(it) }
        return true
    }

    fun edit_geometry(scalar: Curve, path2d: Curve2D, path3d: Curve3D, line: Line2D, polygon: Polygon2D): Long {
        scalar.addPoint(Vector2(0.0, 0.0))
        scalar.setPointValue(0L, 0.75)
        scalar.bakeResolution = 32L
        path2d.addPoint(Vector2(0.0, 0.0))
        path2d.addPoint(Vector2(3.0, 4.0))
        path2d.setPointPosition(1L, Vector2(6.0, 8.0))
        path3d.addPoint(Vector3(0.0, 0.0, 0.0))
        path3d.setPointPosition(0L, Vector3(1.0, 2.0, 3.0))
        line.addPoint(Vector2(0.0, 0.0))
        line.addPoint(Vector2(1.0, 1.0))
        line.roundPrecision = 6L
        polygon.internalVertexCount = 1L
        return geometryState(scalar, path2d, path3d, line, polygon)
    }

    fun refuses_geometry(scalar: Curve, path2d: Curve2D, path3d: Curve3D, line: Line2D, polygon: Polygon2D): Boolean {
        val above = 1L shl 32
        val below = -above
        val rejected = listOf<() -> Unit>(
            { scalar.pointCount = above },
            { scalar.bakeResolution = above + 6L },
            { scalar.removePoint(below) },
            { path2d.setPointCount(above) },
            { path2d.setPointPosition(above, Vector2(-1.0, -1.0)) },
            { path2d.tessellate(maxStages = above + 1L) },
            { path3d.pointCount = above },
            { path3d.getPointPosition(below) },
            { line.removePoint(above) },
            { line.roundPrecision = below + 1L },
            { polygon.internalVertexCount = above },
            { polygon.setInternalVertexCount(below) },
        ).all { call -> runCatching(call).exceptionOrNull() is IllegalArgumentException }
        return rejected && geometryState(scalar, path2d, path3d, line, polygon) == 31L
    }

    private fun geometryState(scalar: Curve, path2d: Curve2D, path3d: Curve3D, line: Line2D, polygon: Polygon2D): Long {
        var result = 0L
        if (scalar.pointCount == 1L && scalar.getPointPosition(0L).y == 0.75 && scalar.bakeResolution == 32L) result += 1L
        if (path2d.pointCount == 2L && path2d.getPointPosition(1L) == Vector2(6.0, 8.0)) result += 2L
        if (path3d.pointCount == 1L && path3d.getPointPosition(0L) == Vector3(1.0, 2.0, 3.0)) result += 4L
        if (line.getPointCount() == 2L && line.getPointPosition(1L) == Vector2(1.0, 1.0) && line.roundPrecision == 6L) result += 8L
        if (polygon.internalVertexCount == 1L && polygon.getPolygon().size == 4) result += 16L
        return result
    }

    fun overflowing_paths(): Map<String, PackedVector2Array> =
        mapOf("too-wide" to PackedVector2Array(listOf(Vector2(Double.MAX_VALUE, 0.0))))
}
