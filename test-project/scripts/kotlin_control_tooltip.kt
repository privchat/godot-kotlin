package test.project

import godot.api.Control
import godot.api.asLabel
import godot.scripting.Godot
import godot.scripting.GodotObject
import godot.scripting.Vector2

class KotlinControlTooltip : Control() {
    private var mode = "custom"
    private var lastBody = 0L
    private var calls = 0L

    fun kotlin_state(): String = "script=KotlinControlTooltip"
    fun tooltip_calls(): Long = calls
    fun tooltip_last_body(): Long = lastBody

    fun configure_tooltip(next: String) {
        mode = next
        lastBody = 0L
    }

    fun _get_tooltip(atPosition: Vector2): String =
        if (mode == "empty" || atPosition.x !in 0.0..size.x) "" else "  $mode hint  "

    fun _make_custom_tooltip(text: String): GodotObject? {
        calls++
        if (mode == "default" || text.isEmpty()) return null
        val label = Godot.instantiate("Label").asLabel()
        label.name = "AuthoredHint"
        label.text = "custom:$text"
        label.visible = mode != "hidden"
        lastBody = label.instanceId
        // The viewport adopts this unparented Control and owns its lifetime.
        return label
    }
}
