package test.project

import godot.api.Control
import godot.api.NodeAutoTranslateMode
import godot.api.asLabel
import godot.scripting.Godot
import godot.scripting.GodotObject
import godot.scripting.Vector2

class KotlinControlTooltip : Control() {
    private var mode = "custom"
    private var lastBody = 0L
    private var calls = 0L
    private var translationMode: Long? = null
    private var translationCalls = 0L
    private var translationPoint = Vector2(0.0, 0.0)

    fun kotlin_state(): String = "script=KotlinControlTooltip"
    fun tooltip_calls(): Long = calls
    fun tooltip_last_body(): Long = lastBody
    fun tooltip_translation_calls(): Long = translationCalls
    fun tooltip_translation_point(): Vector2 = translationPoint

    fun configure_tooltip(next: String) {
        mode = next
        lastBody = 0L
    }

    fun _get_tooltip(atPosition: Vector2): String =
        if (mode == "empty" || atPosition.x !in 0.0..size.x) "" else "  $mode hint  "

    fun tooltip_set_translation_mode(value: Long) {
        translationMode = value
    }

    fun _get_tooltip_auto_translate_mode_at(atPosition: Vector2): Long {
        translationCalls++
        translationPoint = atPosition
        return translationMode ?: if (atPosition.x < size.x / 2.0) {
            NodeAutoTranslateMode.ALWAYS.value
        } else {
            NodeAutoTranslateMode.DISABLED.value
        }
    }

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
