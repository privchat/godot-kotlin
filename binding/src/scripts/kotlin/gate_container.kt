// Matrix 1.15 (P5-159) — `SubViewportContainer._propagate_input_event(event)`, asked before an event goes on to the
// container's SubViewport: `false` keeps it out, so the driver sees whether the child viewport received it.
package test.project

import godot.api.InputEvent
import godot.api.SubViewportContainer

class GateContainer : SubViewportContainer() {
    var asks = 0L
    var open = true

    fun _propagate_input_event(event: InputEvent): Boolean {
        asks++
        return open
    }

    fun kotlin_close(): String {
        open = false
        return "closed"
    }

    fun kotlin_state(): String = "script=GateContainer asks=$asks open=$open"
}
