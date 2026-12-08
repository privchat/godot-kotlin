package test.project

import godot.api.InputEvent
import godot.api.InputMap
import godot.api.Resource
import godot.scripting.InputActionBindingSnapshot
import godot.scripting.StringName
import godot.scripting.captureActionBindings
import godot.scripting.getActionNames
import godot.scripting.replaceActionBindings

class KotlinInputActionBindings : Resource() {
    private var captured: InputActionBindingSnapshot? = null

    fun action_names(): List<StringName> = InputMap.getActionNames()

    fun capture_action(action: StringName): Boolean {
        val next = InputMap.captureActionBindings(this, action) ?: return false
        captured?.release()
        captured = next
        return true
    }

    fun captured_ids(): List<Long> = captured?.events.orEmpty().map { it.instanceId }
    fun captured_deadzone(): Double = captured?.deadzone ?: -1.0

    fun install_saved(action: StringName): Boolean {
        val snapshot = captured ?: return false
        return InputMap.replaceActionBindings(this, action, snapshot.deadzone, snapshot.events)
    }

    fun install_pair(action: StringName, deadzone: Double, first: InputEvent, second: InputEvent): Boolean =
        InputMap.replaceActionBindings(this, action, deadzone, listOf(first, second))

    fun clear_action(action: StringName): Boolean =
        InputMap.replaceActionBindings(this, action, 0.25, emptyList())

    fun clear_capture() {
        captured?.release()
        captured = null
    }

    fun legacy_match(action: StringName): Boolean {
        val legacy: List<Any?> = InputMap.getActions()
        val events = InputMap.actionGetEvents(this, action)
        return try {
            legacy.any { it.toString() == action.text } && events.isNotEmpty() &&
                events.all { it?.ownsReference == true }
        } finally {
            events.forEach { it?.release() }
        }
    }
}
