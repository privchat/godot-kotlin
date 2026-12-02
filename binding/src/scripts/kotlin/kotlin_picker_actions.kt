package test.project

import godot.api.EditorResourcePicker
import godot.api.PopupMenu
import godot.api.asResource
import godot.scripting.Godot
import godot.scripting.ResourcePickerCreateActions
import godot.scripting.Tool

@Tool
class KotlinPickerActions : EditorResourcePicker() {
    private var label = "A"
    private var created = 0L
    private val actions = ResourcePickerCreateActions(this)

    fun configure_action(chosenLabel: String) { label = chosenLabel }
    fun action_count(): Long = created

    fun _set_create_options(menu: PopupMenu?) {
        val chosen = label
        val choice = ResourcePickerCreateActions.Item("Build Gradient $chosen") { createGradient(chosen) }
        actions.publish(menu, if (chosen == "duplicate") listOf(choice, choice) else listOf(choice))
    }

    fun _handle_menu_selected(id: Long): Boolean = actions.handle(id)

    private fun createGradient(name: String) {
        val owned = Godot.instantiateRef("Gradient", this)
        try {
            val gradient = owned.asResource()
            gradient.resourceName = name
            editedResource = gradient
            created += 1
        } finally {
            owned.release()
        }
    }
}
