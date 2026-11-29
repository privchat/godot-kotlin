package godot.scripting

import godot.api.NavigationMeshSourceGeometryData2D
import godot.api.Thread
import godot.binding.NodeAccess
import godot.binding.readProjectedObstructions2D

/** A closed obstruction polygon. Carving bypasses the agent-radius inflation. */
data class NavigationProjectedObstruction2D(val outline: PackedVector2Array, val carve: Boolean = false)

/**
 * Replace every projected obstruction after validating and copying the entire input.
 * Run on the main thread before submitting this source to bake. Do not mutate a source
 * concurrently with an asynchronous bake. An invalid replacement leaves the source intact.
 * An empty list clears the projected obstructions without touching traversable outlines.
 */
fun NavigationMeshSourceGeometryData2D.replaceProjectedObstructions(
    obstructions: List<NavigationProjectedObstruction2D>,
): Boolean {
    if (!Thread.isMainThread() || !NodeAccess.isClassOf(instanceId, "NavigationMeshSourceGeometryData2D")) return false
    if (obstructions.size > MAX_PROJECTED_OBSTRUCTIONS || obstructions.sumOf { it.outline.values.size.toLong() } > MAX_PROJECTED_POINTS) {
        return false
    }
    val encoded = obstructions.map { obstruction ->
        val points = obstruction.outline.values
        if (!validProjectedObstruction(points)) return false
        mapOf(
            "version" to 1L,
            "vertices" to PackedArray.float32(points.flatMap { listOf(it.x, it.y) }),
            "carve" to obstruction.carve,
        )
    }
    setProjectedObstructions(encoded)
    return true
}

/** Read a detached snapshot, or null when the source does not hold supported obstruction records. */
fun NavigationMeshSourceGeometryData2D.projectedObstructionSnapshot(): List<NavigationProjectedObstruction2D>? =
    if (Thread.isMainThread()) readProjectedObstructions2D(instanceId) else null

internal const val MAX_PROJECTED_OBSTRUCTIONS = 128
internal const val MAX_PROJECTED_POINTS = 4096
internal const val MAX_PROJECTED_COORDINATE = 1_000_000_000_000.0

internal fun validProjectedObstruction(points: List<Vector2>): Boolean {
    if (points.size < 3 || points.any { point ->
            point.x !in -MAX_PROJECTED_COORDINATE..MAX_PROJECTED_COORDINATE ||
                point.y !in -MAX_PROJECTED_COORDINATE..MAX_PROJECTED_COORDINATE
        }
    ) return false
    // Use the coordinates that Clipper actually receives. Translate before taking cross products.
    val origin = points.first()
    val originX = origin.x.toFloat().toDouble()
    val originY = origin.y.toFloat().toDouble()
    var twiceArea = 0.0
    for (index in 1 until points.lastIndex) {
        val a = points[index]
        val b = points[index + 1]
        twiceArea += (a.x.toFloat() - originX) * (b.y.toFloat() - originY) -
            (a.y.toFloat() - originY) * (b.x.toFloat() - originX)
    }
    return twiceArea != 0.0
}
