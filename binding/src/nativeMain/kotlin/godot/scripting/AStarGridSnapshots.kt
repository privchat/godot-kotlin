@file:OptIn(kotlinx.cinterop.ExperimentalForeignApi::class)

package godot.scripting

import godot.api.AStarGrid2D
import godot.binding.NodeAccess
import godot.binding.mathSArg
import godot.binding.readAStarGridPoints

private const val MAX_ASTAR_GRID_SNAPSHOT_POINTS = 4096

/** A detached point in an AStarGrid2D, in the grid's native coordinate and precision conventions. */
data class AStarGridPointSnapshot(
    val id: Vector2i,
    val position: Vector2,
    val solid: Boolean,
    val weightScale: Double,
)

/**
 * Read the intersection of [selection] and the initialized grid in row-major order.
 *
 * A negative size or an endpoint outside the engine's Int32 range is refused. Empty and disjoint
 * selections return an empty list. A dirty grid or an invalid engine point refuses the entire snapshot.
 * At most 4,096 points may be read per call after clipping. Select smaller regions to read a larger grid.
 *
 * @throws IllegalArgumentException if the dimensions, endpoint, or point count are out of bounds.
 * @throws IllegalStateException if the grid is dirty or returns invalid point data.
 */
fun AStarGrid2D.getPointSnapshotsInRegion(selection: Rect2i): List<AStarGridPointSnapshot> {
    val selectionEnd = checkedEnd(selection)
    check(!isDirty()) { "AStarGrid2D must be updated before reading point snapshots" }
    val grid = getRegion()
    val gridEnd = checkedEnd(grid)
    val startX = maxOf(selection.position.x, grid.position.x)
    val startY = maxOf(selection.position.y, grid.position.y)
    val endX = minOf(selectionEnd.x, gridEnd.x)
    val endY = minOf(selectionEnd.y, gridEnd.y)
    if (endX <= startX || endY <= startY) return emptyList()

    val clipped = Rect2i(startX, startY, endX - startX, endY - startY)
    val count = clipped.size.x.toLong() * clipped.size.y
    require(count <= MAX_ASTAR_GRID_SNAPSHOT_POINTS) { "AStarGrid2D selection exceeds the 4096-point snapshot limit" }
    var result: List<AStarGridPointSnapshot>? = null
    NodeAccess.callGenerated(instanceId, "AStarGrid2D", "get_point_data_in_region", 3893818462L, 1,
        listOf(mathSArg(clipped)), consumeRaw = { answer ->
            result = readAStarGridPoints(answer, clipped, count.toInt())
        })
    return checkNotNull(result) { "AStarGrid2D.get_point_data_in_region returned invalid point data" }
}

private fun checkedEnd(region: Rect2i): Vector2i {
    require(region.size.x >= 0 && region.size.y >= 0) { "AStarGrid2D region sizes must be non-negative" }
    val x = region.position.x.toLong() + region.size.x
    val y = region.position.y.toLong() + region.size.y
    require(x <= Int.MAX_VALUE && y <= Int.MAX_VALUE) { "AStarGrid2D region endpoint exceeds Int32" }
    return Vector2i(x.toInt(), y.toInt())
}
