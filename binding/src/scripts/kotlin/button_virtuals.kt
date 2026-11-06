// Matrix 1.15 (P5-146) — BaseButton and Range virtuals reached through the engine: `_pressed` and `_toggled` when a
// real left click pushed through the viewport presses a toggle Button, and `_value_changed` when the engine's own
// value setter moves a slider (Range::set_value → _notify_value_changed).
package test.project

import godot.api.Button

class ButtonVirtuals : Button() {
    var presses = 0L
    var toggles = ""

    fun _pressed() {
        presses++
    }

    fun _toggled(toggledOn: Boolean) {
        toggles += if (toggledOn) "on;" else "off;"
    }

    fun kotlin_state(): String = "script=ButtonVirtuals presses=$presses toggles=$toggles"
}
