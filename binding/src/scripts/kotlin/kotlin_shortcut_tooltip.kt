package test.project

import godot.api.Button
import godot.api.InputEventKey
import godot.api.Shortcut
import godot.scripting.Node

class KotlinShortcutTooltip : Node() {
    fun bind(button: Button, shortcut: Shortcut) {
        button.shortcut = shortcut
    }

    fun rebind(shortcut: Shortcut, key: InputEventKey) {
        shortcut.setEvents(listOf(key))
    }

    fun mutate(button: Button, action: String) {
        when (action) {
            "hide" -> button.shortcutInTooltip = false
            "show" -> button.shortcutInTooltip = true
            "clear" -> button.shortcut = null
            "describe" -> button.tooltipText = "Restore health"
            "empty" -> button.tooltipText = ""
            else -> error("Unknown shortcut action: $action")
        }
    }
}
