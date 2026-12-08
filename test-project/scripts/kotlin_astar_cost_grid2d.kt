package test.project

import godot.api.AStarGrid2D
import godot.scripting.Vector2i

class KotlinAStarCostGrid2D : AStarGrid2D() {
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

    private fun distance(from: Vector2i, to: Vector2i): Double {
        return kotlin.math.abs(from.x - to.x).toDouble() + kotlin.math.abs(from.y - to.y).toDouble()
    }

    fun _estimate_cost(fromId: Vector2i, endId: Vector2i): Double {
        costCalls += 1
        if (testEstimate && fromId == Vector2i(-1, 0)) {
            targetCalls += 1
            return testValue
        }
        return distance(fromId, endId)
    }

    fun _compute_cost(fromId: Vector2i, toId: Vector2i): Double {
        costCalls += 1
        val edge = if (useAlternate) Vector2i(-2, -1) else Vector2i(-1, 0)
        if (!testEstimate && fromId == Vector2i(-2, 0) && toId == edge) {
            targetCalls += 1
            return testValue
        }
        return distance(fromId, toId)
    }
}
