// Matrix 1.15 — Control virtuals the engine itself calls, each reached through its engine-side path rather than a
// direct script call: `_get_minimum_size` (read by `get_combined_minimum_size`), `_get_tooltip` (by `get_tooltip`)
// and `_has_point` (by the viewport's GUI picking, so a pointer outside the rectangle can still hover the control).
package test.project

import godot.api.Control
import godot.api.InputEvent
import godot.api.asInputEventMouseButtonOrNull
import godot.scripting.Vector2

class ControlVirtuals : Control() {
    var sizeAsks = 0L
    var tooltipAsks = 0L
    var pointAsks = 0L
    var clicks = 0L
    var lastPoint = ""

    private var minimumSize = Vector2(40.0, 30.0)

    fun kotlin_set_minimum(x: Double, y: Double) {
        minimumSize = Vector2(x, y)
    }

    fun _get_minimum_size(): Vector2 {
        sizeAsks++
        return minimumSize
    }

    fun _get_tooltip(atPosition: Vector2): String {
        tooltipAsks++
        return "kotlin tip at ${atPosition.x.toLong()},${atPosition.y.toLong()}"
    }

    /** Claims a 100×100 square from its origin, much larger than the control's own 10×10 rectangle. */
    fun _has_point(point: Vector2): Boolean {
        pointAsks++
        val inside = point.x in 0.0..100.0 && point.y in 0.0..100.0
        lastPoint = "${point.x},${point.y}=$inside"
        return inside
    }

    /** The GUI routes a press here only if picking chose this control — at (50,50) that is `_has_point`'s doing. */
    fun _gui_input(event: InputEvent) {
        if (event.asInputEventMouseButtonOrNull()?.pressed == true) clicks++
    }

    // Matrix 1.15 (P5-101) — drag and drop, reached through the viewport's own GUI input handling: a press, a motion
    // past the drag threshold (`_get_drag_data` on the source), motion over a target (`_can_drop_data`), the release
    // (`_can_drop_data` again, then `_drop_data`). The payload is a Variant (`Any?`), as in GDScript.
    // Canvas transforms can return an integer pixel just below its boundary.
    // Preserve the fixture's truncation for genuinely fractional coordinates.
    private fun dragPixel(value: Double): Long {
        val nearest = kotlin.math.round(value)
        return if (kotlin.math.abs(value - nearest) <= 0.0001) nearest.toLong() else value.toLong()
    }

    var dragAsks = 0L
    var dropChecks = 0L
    var dropped = ""
    var acceptDrops = true

    fun _get_drag_data(atPosition: Vector2): Any? {
        dragAsks++
        return "payload@${dragPixel(atPosition.x)},${dragPixel(atPosition.y)}"
    }

    fun _can_drop_data(atPosition: Vector2, data: Any?): Boolean {
        dropChecks++
        return acceptDrops && data is String
    }

    fun _drop_data(atPosition: Vector2, data: Any?) {
        dropped = "$data->${dragPixel(atPosition.x)},${dragPixel(atPosition.y)}"
    }

    fun kotlin_refuse_drops(): String {
        acceptDrops = false
        return "refusing"
    }

    fun kotlin_drag_state(): String = "drag=$dragAsks checks=$dropChecks dropped=$dropped"

    fun kotlin_state(): String = "script=ControlVirtuals size=$sizeAsks tooltip=$tooltipAsks point=$pointAsks clicks=$clicks last=$lastPoint"
}
