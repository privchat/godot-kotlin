package test.project

import godot.api.AStar2D

class KotlinAStar2D : AStar2D() {
    fun kotlin_state(): String = "script=KotlinAStar2D"

    private val startId = 1L shl 40
    private var estimated = false
    private var penalized = false
    private var rejected = false

    fun _estimate_cost(fromId: Long, endId: Long): Double {
        if (fromId == startId && endId == startId + 3) estimated = true
        return 0.0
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

    fun kotlin_astar_state(): String = "estimated=$estimated penalized=$penalized rejected=$rejected"
}
