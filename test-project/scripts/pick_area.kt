// Matrix 1.15 (P5-129) — a virtual the viewport's physics picking calls: `_input_event(viewport, event, shapeIdx)` on
// an Area2D under a mouse press, with the engine's own Viewport, InputEvent and shape index.
package test.project

import godot.api.Area2D
import godot.api.InputEvent
import godot.api.Viewport
import godot.api.asInputEventMouseButtonOrNull

class PickArea : Area2D() {
    var picks = 0L
    var lastShape = -1L
    var viewportSeen = false

    fun _input_event(viewport: Viewport, event: InputEvent, shapeIdx: Long) {
        val press = event.asInputEventMouseButtonOrNull() ?: return
        if (!press.pressed) return
        picks++
        lastShape = shapeIdx
        viewportSeen = viewport.instanceId != 0L
    }

    fun kotlin_state(): String = "script=PickArea picks=$picks shape=$lastShape viewport=$viewportSeen"
}
