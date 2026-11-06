// Matrix 1.15 (P5-159) — `Control._get_cursor_shape(position)`, asked by the viewport for the control under the pointer.
package test.project

import godot.api.Control
import godot.scripting.Vector2

class CursorControl : Control() {
    var asks = 0L
    var lastPoint = ""

    fun _get_cursor_shape(atPosition: Vector2): Long {
        asks++
        lastPoint = "${atPosition.x.toLong()},${atPosition.y.toLong()}"
        return 2L /* CURSOR_POINTING_HAND */
    }

    fun kotlin_state(): String = "script=CursorControl asks=${asks > 0} last=$lastPoint"
}
