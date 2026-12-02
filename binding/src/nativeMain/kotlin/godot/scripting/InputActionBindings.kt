@file:OptIn(kotlinx.cinterop.ExperimentalForeignApi::class)

package godot.scripting

import godot.api.Input
import godot.api.InputEvent
import godot.api.InputEventJoypadButton
import godot.api.InputEventJoypadMotion
import godot.api.InputEventKey
import godot.api.InputEventMouseButton
import godot.api.InputMap
import godot.api.Thread
import godot.binding.NodeAccess
import godot.binding.readTypedStringNames
import godot.binding.variantTypeOf
import godot.gdext.GDEXTENSION_VARIANT_TYPE_NIL

private const val MAX_ACTION_BINDINGS = 256
private const val ALL_DEVICES = -1L
private const val KEYBOARD_DEVICE = 16L
private const val MOUSE_DEVICE = 32L

/** Copies of an action's binding resources, independently leased to the script that captured them. */
class InputActionBindingSnapshot internal constructor(val deadzone: Double, val events: List<InputEvent>) {
    /** Return every event lease. The owning script also returns them when it is destroyed. */
    fun release() {
        events.forEach { it.release() }
    }
}

/** Copy the native action names in InputMap order. Call on the main thread. */
fun InputMap.getActionNames(): List<StringName> {
    check(Thread.isMainThread()) { "InputMap actions must be read on the main thread" }
    var names: List<StringName>? = null
    NodeAccess.callGenerated(instanceId, "InputMap", "get_actions", 2915620761L, 0, emptyList(),
        consumeRaw = { names = readTypedStringNames(it) })
    return checkNotNull(names) { "InputMap returned invalid action names" }
}

/**
 * Copy up to 256 keyboard, mouse button, joypad button, or joypad axis bindings and their deadzone.
 * An unavailable action, attached script, or invalid event refuses the snapshot. Copies are never installed
 * in InputMap by this call. Their engine lifetime is owned by [owner].
 */
fun InputMap.captureActionBindings(owner: GodotScript, action: StringName): InputActionBindingSnapshot? {
    if (!Thread.isMainThread() || !validActionName(action) || !hasAction(action)) return null
    val deadzone = actionGetDeadzone(action)
    if (!validDeadzone(deadzone)) return null
    val original = actionGetEvents(owner, action)
    return try {
        val copies = copyBindings(owner, original, forInstallation = false) ?: return null
        InputActionBindingSnapshot(deadzone, copies)
    } finally {
        original.forEach { it?.release() }
    }
}

/**
 * Validate and copy all proposed bindings before changing an existing action on the main thread.
 * A pressed action or an invalid, unsupported, or duplicate binding refuses the entire change.
 * An empty list clears its bindings. The input resources remain available for editing after installation.
 */
fun InputMap.replaceActionBindings(
    owner: GodotScript, action: StringName, deadzone: Double, events: List<InputEvent>,
): Boolean {
    if (!Thread.isMainThread() || !validActionName(action) || !validDeadzone(deadzone) ||
        !hasAction(action) || Input.isActionPressed(action)
    ) return false
    val copies = copyBindings(owner, events, forInstallation = true) ?: return false
    return try {
        if (!hasAction(action) || Input.isActionPressed(action)) return false
        actionEraseEvents(action)
        actionSetDeadzone(action, deadzone)
        copies.forEach { actionAddEvent(action, it) }
        true
    } finally {
        copies.forEach { it.release() }
    }
}

private fun validActionName(action: StringName): Boolean =
    action.text.isNotEmpty() && '\u0000' !in action.text

private fun validDeadzone(deadzone: Double): Boolean = deadzone in 0.0..1.0

private fun copyBindings(
    owner: GodotScript, events: List<InputEvent?>, forInstallation: Boolean,
): List<InputEvent>? {
    if (events.size > MAX_ACTION_BINDINGS) return null
    val copies = ArrayList<InputEvent>(events.size)
    var complete = false
    try {
        for (event in events) {
            if (event == null || !validBinding(event)) return null
            val duplicated = event.duplicate(owner) ?: return null
            val copy = InputEvent.wrap(duplicated.instanceId)
            copy.referenceTicket = duplicated.referenceTicket
            duplicated.referenceTicket = 0L
            copies.add(copy)
            if (forInstallation) {
                if (copy.device == 0L) {
                    when (copy.className) {
                        "InputEventKey" -> copy.device = KEYBOARD_DEVICE
                        "InputEventMouseButton" -> copy.device = MOUSE_DEVICE
                    }
                }
                // InputMap compares the already installed event against each new event, including its device.
                if (copies.asSequence().take(copies.lastIndex).any { previous ->
                        (previous.device == ALL_DEVICES || previous.device == copy.device) && previous.isMatch(copy, true)
                    }
                ) return null
            }
        }
        complete = true
        return copies
    } finally {
        if (!complete) copies.forEach { it.release() }
    }
}

private fun validBinding(event: InputEvent): Boolean {
    if ((event.referenceTicket != 0L && !event.ownsReference) || !event.isAlive || event.device < ALL_DEVICES)
        return false
    val supported = when (event.className) {
        "InputEventKey" -> InputEventKey.wrap(event.instanceId).let { key ->
            listOf(key.keycode, key.physicalKeycode, key.keyLabel).all { it.value in 0L..0x1ffffffL } &&
                key.location.value in 0L..2L && key.isMatch(key, true)
        }
        "InputEventMouseButton" -> InputEventMouseButton.wrap(event.instanceId).let {
            it.buttonIndex.value in 1L..9L && it.factor.toFloat().isFinite()
        }
        "InputEventJoypadButton" -> InputEventJoypadButton.wrap(event.instanceId).let {
            it.buttonIndex.value in 0L..127L
        }
        "InputEventJoypadMotion" -> InputEventJoypadMotion.wrap(event.instanceId).let {
            it.axis.value in 0L..9L && it.axisValue in -1.0..1.0 && it.axisValue != 0.0
        }
        else -> false
    }
    if (!supported) return false
    var scriptless = false
    NodeAccess.callGenerated(event.instanceId, "Object", "get_script", 1214101251L, 0, emptyList(),
        consumeRaw = { scriptless = variantTypeOf(it) == GDEXTENSION_VARIANT_TYPE_NIL })
    return scriptless
}
