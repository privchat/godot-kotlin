package test.project

import godot.api.EditorResourcePicker
import godot.api.PopupMenu
import godot.api.asResource
import godot.scripting.Godot
import godot.scripting.Tool

@Tool
class KotlinResourcePickerProbe : EditorResourcePicker() {
    private var menus = 0L
    private var selections = 0L

    fun _set_create_options(menu: PopupMenu?) {
        if (menu == null) return
        menus += 1
        menu.addItem("Create Probe Gradient", 800L)
    }

    fun _handle_menu_selected(id: Long): Boolean {
        if (id != 800L) return false
        selections += 1
        val owned = Godot.instantiateRef("Gradient", this)
        val gradient = owned.asResource()
        gradient.resourceName = "picker probe"
        editedResource = gradient
        owned.release()
        return true
    }

    fun kotlin_picker_counts(): String = "$menus:$selections"

    fun kotlin_state(): String = "script=KotlinResourcePickerProbe"
}
