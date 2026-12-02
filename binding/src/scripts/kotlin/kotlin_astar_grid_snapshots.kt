package test.project

import godot.api.AStarGrid2D
import godot.api.Resource
import godot.scripting.AStarGridPointSnapshot
import godot.scripting.Rect2i
import godot.scripting.Vector2
import godot.scripting.Vector2i
import godot.scripting.getPointSnapshotsInRegion

class KotlinAStarGridSnapshots : Resource() {
    private var points: List<AStarGridPointSnapshot> = emptyList()

    fun capture_grid(grid: AStarGrid2D, selection: Rect2i): Boolean {
        val captured = runCatching { grid.getPointSnapshotsInRegion(selection) }.getOrNull() ?: return false
        points = captured
        return true
    }

    fun query_count(grid: AStarGrid2D, selection: Rect2i): Long =
        runCatching { grid.getPointSnapshotsInRegion(selection).size.toLong() }.getOrDefault(-1L)

    fun budget_refused(grid: AStarGrid2D, selection: Rect2i): Boolean {
        val error = runCatching { grid.getPointSnapshotsInRegion(selection) }.exceptionOrNull()
        return error is IllegalArgumentException && error.message == "AStarGrid2D selection exceeds the 4096-point snapshot limit"
    }

    fun point_rows(): List<String> = points.map { point ->
        "${point.id.x},${point.id.y}:${(point.position.x * 2).toLong()},${(point.position.y * 2).toLong()}:" +
            "${if (point.solid) 1 else 0}:${(point.weightScale * 2).toLong()}"
    }

    fun apply_grid(grid: AStarGrid2D): Boolean {
        if (grid.isDirty() || points.any { !grid.isInBoundsv(it.id) || grid.getPointPosition(it.id) != it.position })
            return false
        for ((id, _, solid, weight) in points) {
            grid.setPointSolid(id, solid)
            grid.setPointWeightScale(id, weight)
        }
        return true
    }

    fun legacy_grid_rows(grid: AStarGrid2D, selection: Rect2i): Boolean {
        val legacy: List<Map<String, Any?>> = grid.getPointDataInRegion(selection)
        return legacy.isNotEmpty() && legacy.all { row ->
            row["id"] is Vector2i && row["position"] is Vector2 && row["solid"] is Boolean && row["weight_scale"] is Double
        }
    }
}
