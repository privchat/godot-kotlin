package test.project

import godot.api.AStar3D
import godot.scripting.Vector3

class KotlinAStar3D : AStar3D() {
    private val startId = 9007199254740993L
    private var estimated = false
    private var penalized = false
    private var rejected = false

    fun kotlin_state(): String = "script=KotlinAStar3D"

    fun kotlin_astar_observations(): String = "estimated=$estimated penalized=$penalized rejected=$rejected"

    fun _estimate_cost(fromId: Long, endId: Long): Double {
        if (fromId == startId && endId == startId + 3) estimated = true
        return when (fromId) {
            endId -> 0.0
            startId -> 2.0
            else -> 1.0
        }
    }

    fun _compute_cost(fromId: Long, toId: Long): Double {
        if (fromId == startId && toId == startId + 1) {
            penalized = true
            return 100.0
        }
        return 1.0
    }

    fun _filter_neighbor(fromId: Long, neighborId: Long): Boolean {
        val blocked = fromId == startId && neighborId == startId + 2
        if (blocked) rejected = true
        return blocked
    }

    fun kotlin_astar_query_paths(
        fromId: Long, toId: Long, allowPartial: Boolean, ids: List<Long>, positions: List<Vector3>,
    ): Boolean = getIdPath(fromId, toId, allowPartial) == ids && getPointPath(fromId, toId, allowPartial) == positions
}
