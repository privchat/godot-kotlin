package test.project

import godot.api.EditorDock
import godot.api.EditorPlugin
import godot.scripting.EditorDockMount
import godot.scripting.Tool
import godot.scripting.mountRelocatableDock

@Tool
class KotlinRelocatableDockHost : EditorPlugin() {
    private var mount: EditorDockMount? = null
    private val placements = mutableListOf<String>()
    private var guarded = true

    fun mount_one(dock: EditorDock, slot: Long): Boolean {
        val mounted = mountRelocatableDock(dock, EditorDock.DockSlot(slot)) { event ->
            placements += "${event.slot.value}:${event.layout.value}"
            guarded = guarded && mount?.close() == false && mount?.relocate(EditorDock.DockSlot.LEFT_BL) == false
        } ?: return false
        mount = mounted
        return true
    }

    fun move_one(slot: Long): Boolean = mount?.relocate(EditorDock.DockSlot(slot)) == true
    fun close_one(): Boolean = mount?.close() == true
    fun guarded_close(): Boolean = guarded
    fun managed_trail(): String = placements.joinToString(",")
}
