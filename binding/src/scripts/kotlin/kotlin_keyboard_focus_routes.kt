package test.project

import godot.api.Control
import godot.api.Side
import godot.scripting.GodotSignal
import godot.scripting.Node
import godot.scripting.NodePath

class KotlinKeyboardFocusRoutes : Node() {
    private var entered = 0L

    fun watch_focus(control: Control) {
        check(GodotSignal.of(control, "focus_entered").connect(this) { entered++ } != 0L)
    }

    fun configure_route(control: Control, target: NodePath): Boolean {
        control.setFocusNext(target)
        control.setFocusPrevious(target)
        control.setFocusNeighbor(Side.RIGHT, target)
        return control.getFocusNext() == target && control.getFocusPrevious() == target &&
            control.getFocusNeighbor(Side.RIGHT) == target
    }

    fun focus_count(): Long = entered
}
