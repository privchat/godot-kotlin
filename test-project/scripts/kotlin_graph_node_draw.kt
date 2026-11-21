package test.project

import godot.api.GraphNode
import godot.api.asCanvasItem
import godot.scripting.Color
import godot.scripting.GodotObject
import godot.scripting.Vector2
import godot.scripting.Vector2i

class KotlinGraphNodeDraw : GraphNode() {
    private var left: Vector2i? = null
    private var right: Vector2i? = null
    private var valid = true

    fun kotlin_state(): String = "script=KotlinGraphNodeDraw"

    fun kotlin_reset_ports() {
        left = null
        right = null
        valid = true
    }

    fun kotlin_port_draw_mask(): Long {
        val leftPosition = left
        val rightPosition = right
        if (!valid || (leftPosition != null && rightPosition != null &&
                (leftPosition.x >= rightPosition.x || leftPosition.y != rightPosition.y))) return -1L
        return (if (leftPosition != null) 1L else 0L) + (if (rightPosition != null) 2L else 0L)
    }

    fun _draw_port(slot: Long, position: Vector2i, leftPort: Boolean, color: Color) {
        val expected = if (leftPort) Color(1.0, 0.0, 0.0, 1.0) else Color(0.0, 0.0, 1.0, 1.0)
        if (slot != 0L || position.x < 0 || position.y <= 0 || color != expected) {
            valid = false
            return
        }
        GodotObject.wrap(instanceId).asCanvasItem().drawCircle(Vector2(position.x.toDouble(), position.y.toDouble()), 3.0, color)
        if (leftPort) left = position else right = position
    }
}
