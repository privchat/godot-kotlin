// P3-2a — a Control script: the base is a UI class, a Node export is legal because Control derives from Node, and
// the wrapper's layout members are the script's own.
package test.project

import godot.api.Control
import godot.scripting.Export
import godot.scripting.Node
import godot.scripting.Vector2

class HudPanel : Control() {
    @Export var target: Node? = null
    @Export var caption: String = "hud"

    var readied = 0L

    override fun _ready() {
        readied += 1L
        customMinimumSize = Vector2(64.0, 32.0)
    }

    fun kotlin_target_name(): String = target?.name ?: "none"

    fun kotlin_min_width(): Double = customMinimumSize.x

    fun kotlin_state(): String = "script=HudPanel ready=$readied caption=$caption target=${kotlin_target_name()}"
}
