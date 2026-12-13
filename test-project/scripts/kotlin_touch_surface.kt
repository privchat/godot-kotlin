package test.project

import godot.api.Control
import godot.api.InputEvent
import godot.api.asInputEventScreenTouchOrNull
import godot.api.asInputEventScreenDragOrNull
import godot.scripting.Vector2

/** Snapshot values inside the borrowed GUI callback. Never retain the event. */
class KotlinTouchSurface : Control() {
    private var calls = 0L
    private var phase = ""
    private var finger = -1L
    private var point = Vector2(0.0, 0.0)
    private var delta = point
    private var raw = point

    fun _gui_input(event: InputEvent) {
        val touch = event.asInputEventScreenTouchOrNull()
        if (touch != null) {
            finger = touch.index
            point = touch.position
            phase = when {
                touch.canceled -> "cancel"
                touch.pressed -> "down"
                else -> "up"
            }
        } else {
            val drag = event.asInputEventScreenDragOrNull() ?: return
            finger = drag.index
            point = drag.position
            delta = drag.relative
            raw = drag.screenRelative
            phase = "drag"
        }
        calls++
    }

    fun touch_state(): String = "$calls:$finger:$phase"
    fun touch_point(): Vector2 = point
    fun touch_delta(): Vector2 = delta
    fun touch_raw(): Vector2 = raw
}
