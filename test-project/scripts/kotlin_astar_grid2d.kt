package test.project

import godot.api.AStarGrid2D
import godot.scripting.Vector2i

class KotlinAStarGrid2D : AStarGrid2D() {
    fun kotlin_state(): String = "script=KotlinAStarGrid2D"

    private var estimated = false
    private var penalized = false

    fun _estimate_cost(fromId: Vector2i, endId: Vector2i): Double {
        if (fromId == Vector2i(-2, 0) && endId == Vector2i(0, 0)) estimated = true
        return 0.0
    }

    fun _compute_cost(fromId: Vector2i, toId: Vector2i): Double {
        if (fromId == Vector2i(-2, 0) && toId == Vector2i(-1, 0)) penalized = true
        return if (toId == Vector2i(-1, 0)) 100.0 else 1.0
    }

    fun kotlin_astar_state(): String = "estimated=$estimated penalized=$penalized"
}
