package test.project

import godot.api.AStar3D

class KotlinAStarCost3D : AStar3D() {
    private var testEstimate = false
    private var testValue = 0.0
    private var useAlternate = false
    private var costCalls = 0L
    private var targetCalls = 0L

    fun configure(estimate: Boolean, value: Double, alternate: Boolean) {
        testEstimate = estimate
        testValue = value
        useAlternate = alternate
        costCalls = 0L
        targetCalls = 0L
    }

    fun cost_calls(): Long = costCalls
    fun target_calls(): Long = targetCalls

    private fun distance(from: Long, to: Long): Double {
        val a = getPointPosition(from)
        val b = getPointPosition(to)
        return kotlin.math.sqrt((a.x - b.x) * (a.x - b.x) + (a.y - b.y) * (a.y - b.y) + (a.z - b.z) * (a.z - b.z))
    }

    fun _estimate_cost(fromId: Long, endId: Long): Double {
        costCalls += 1
        if (testEstimate && fromId == 1099511627777L) {
            targetCalls += 1
            return testValue
        }
        return distance(fromId, endId)
    }

    fun _compute_cost(fromId: Long, toId: Long): Double {
        costCalls += 1
        val edge = if (useAlternate) 1099511627778L else 1099511627777L
        if (!testEstimate && fromId == 1099511627776L && toId == edge) {
            targetCalls += 1
            return testValue
        }
        return distance(fromId, toId)
    }
}
