package godot.scripting

import godot.api.NavigationMeshSourceGeometryData3D
import godot.api.Thread
import godot.binding.NodeAccess
import godot.binding.readProjectedObstructions3D

/** A polygon projected onto XZ and extruded from [elevation] by [height]. */
data class NavigationProjectedObstruction3D(
    val outline: PackedVector3Array,
    val elevation: Double,
    val height: Double,
    val carve: Boolean = false,
)

/**
 * Validate and copy the entire replacement before calling the engine setter.
 * Call from the main thread before submitting the source for a bake. Keep the source unchanged during an asynchronous bake.
 * An empty list clears projected obstructions and leaves the source triangles in place.
 */
fun NavigationMeshSourceGeometryData3D.replaceProjectedObstructions(
    obstructions: List<NavigationProjectedObstruction3D>,
): Boolean {
    if (!Thread.isMainThread() || !NodeAccess.isClassOf(instanceId, "NavigationMeshSourceGeometryData3D")) return false
    if (obstructions.size > MAX_PROJECTED_OBSTRUCTIONS ||
        obstructions.sumOf { it.outline.values.size.toLong() } > MAX_PROJECTED_POINTS) return false
    val encoded = obstructions.map { obstruction ->
        if (!obstruction.validForProjection()) return false
        mapOf(
            "version" to 1L,
            "vertices" to PackedArray.float32(obstruction.outline.values.flatMap { listOf(it.x, it.y, it.z) }),
            "elevation" to obstruction.elevation.toFloat().toDouble(),
            "height" to obstruction.height.toFloat().toDouble(),
            "carve" to obstruction.carve,
        )
    }
    setProjectedObstructions(encoded)
    return true
}

/** Return detached records, or null if the source holds unsupported obstruction data. */
fun NavigationMeshSourceGeometryData3D.projectedObstructionSnapshot(): List<NavigationProjectedObstruction3D>? =
    if (Thread.isMainThread()) readProjectedObstructions3D(instanceId) else null

internal fun NavigationProjectedObstruction3D.validForProjection(): Boolean {
    if (elevation !in -MAX_PROJECTED_COORDINATE..MAX_PROJECTED_COORDINATE ||
        height !in 0.0..MAX_PROJECTED_COORDINATE ||
        outline.values.any { it.y !in -MAX_PROJECTED_COORDINATE..MAX_PROJECTED_COORDINATE }) return false
    return validProjectedObstruction(outline.values.map { Vector2(it.x, it.z) })
}
