// P3-2a — a Control script: the base is a UI class, a Node export is legal because Control derives from Node, and
// the wrapper's layout members are the script's own.
// P3-2c — engine virtuals whose parameters are wrapper classes reach Kotlin: `_gui_input(event: InputEvent)` is
// called by the engine for GUI input on this control, and `_draw()` when it redraws; wrapper classes are also plain
// method parameters and returns (`kotlin_body_name`, `kotlin_echo_texture`).
package test.project

import godot.api.CharacterBody2D
import godot.api.Control
import godot.api.InputEvent
import godot.api.Texture2D
import godot.api.asInputEventMouseButtonOrNull
import godot.scripting.Export
import godot.scripting.Node
import godot.scripting.Vector2

class HudPanel : Control() {
    @Export var target: Node? = null
    @Export var caption: String = "hud"

    var readied = 0L
    var clicks = 0L
    var lastButton = 0L
    var draws = 0L

    override fun _ready() {
        readied += 1L
        customMinimumSize = Vector2(64.0, 32.0)
    }

    fun _gui_input(event: InputEvent) {
        val button = event.asInputEventMouseButtonOrNull() ?: return
        if (button.pressed) {
            clicks += 1L
            lastButton = button.buttonIndex.value
        }
    }

    fun _draw() {
        draws += 1L
    }

    fun kotlin_target_name(): String = target?.name ?: "none"

    fun kotlin_min_width(): Double = customMinimumSize.x

    fun kotlin_input(): String = "clicks=$clicks button=$lastButton draws=$draws"

    fun kotlin_body_name(body: CharacterBody2D?): String = body?.name ?: "none"

    fun kotlin_echo_texture(texture: Texture2D?): Texture2D? = texture

    fun kotlin_state(): String = "script=HudPanel ready=$readied caption=$caption target=${kotlin_target_name()}"
}
