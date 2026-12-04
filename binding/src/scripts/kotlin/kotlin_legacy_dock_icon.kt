package test.project

import godot.api.Control
import godot.api.EditorPlugin
import godot.api.Texture2D
import godot.scripting.Tool

@Tool
class KotlinLegacyDockIcon : EditorPlugin() {
    fun mount_dock(control: Control) = addControlToDock(EditorPlugin.DockSlot.LEFT_UL, control)

    fun install_icon(control: Control, icon: Texture2D) = setDockTabIcon(control, icon)

    fun clear_icon(control: Control) = setDockTabIcon(control, null)

    fun unmount_dock(control: Control) = removeControlFromDocks(control)
}
