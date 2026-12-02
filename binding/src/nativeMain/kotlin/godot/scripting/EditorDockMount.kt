package godot.scripting

import godot.api.EditorDock
import godot.api.EditorInterface
import godot.api.EditorPlugin
import godot.api.Engine
import godot.api.Thread
import godot.api.getParent
import godot.binding.NodeAccess

/** The fixed slot and layout of an explicitly mounted dock. */
data class EditorDockPlacement(val slot: EditorDock.DockSlot, val layout: EditorDock.DockLayout)

/**
 * Owns a fixed-slot editor dock and its children. The hosting plugin closes the mount before leaving the editor.
 * Relocate through this handle while the dock is still in its managed slot.
 */
class EditorDockMount internal constructor(
    private val ownerId: Long,
    private val dockId: Long,
    private var parentId: Long,
    initial: EditorDockPlacement,
    private var onRelocated: ((EditorDockPlacement) -> Unit)?,
) {
    var placement: EditorDockPlacement = initial
        private set
    private var active = true
    private var moving = false

    /** Re-register the same control in the target slot and notify once after the new parent is installed. */
    fun relocate(slot: EditorDock.DockSlot): Boolean {
        val next = dockPlacement(slot) ?: return false
        val dock = registeredDock() ?: return false
        if (dock.getParent()?.instanceId != parentId || next.layout !in dock.availableLayouts) return false
        if (placement == next) return true

        val host = EditorPlugin.wrap(ownerId)
        moving = true
        try {
            host.removeDock(dock)
            dock.defaultSlot = next.slot
            host.addDock(dock)
            val movedParent = dock.getParent()?.instanceId
            if (movedParent == null || movedParent == parentId ||
                EditorInterface.getDockByName(dock.title)?.instanceId != dockId
            ) {
                host.removeDock(dock)
                dock.defaultSlot = placement.slot
                host.addDock(dock)
                parentId = dock.getParent()?.instanceId ?: 0L
                return false
            }
            parentId = movedParent
            placement = next
            onRelocated?.invoke(next)
            return true
        } finally {
            moving = false
        }
    }

    /** Unregister and free this dock and its contents once. */
    fun close(): Boolean {
        val dock = registeredDock() ?: return false
        active = false
        onRelocated = null
        EditorPlugin.wrap(ownerId).removeDock(dock)
        dock.free()
        return true
    }

    private fun registeredDock(): EditorDock? {
        if (!active || moving || !Thread.isMainThread() || !Engine.isEditorHint() ||
            !NodeAccess.isClassOf(ownerId, "EditorPlugin") || !NodeAccess.isClassOf(dockId, "EditorDock")
        ) return null
        val dock = EditorDock.wrap(dockId)
        if (dock.title.isBlank() || EditorInterface.getDockByName(dock.title)?.instanceId != dockId) return null
        return dock
    }
}

/** Transfer an unparented dock to a fixed editor slot. A refused mount leaves it with the caller. */
fun EditorPlugin.mountRelocatableDock(
    dock: EditorDock,
    slot: EditorDock.DockSlot,
    onRelocated: (EditorDockPlacement) -> Unit = {},
): EditorDockMount? {
    val initial = dockPlacement(slot) ?: return null
    if (!Thread.isMainThread() || !Engine.isEditorHint() ||
        !NodeAccess.isClassOf(instanceId, "EditorPlugin") || !NodeAccess.isClassOf(dock.instanceId, "EditorDock") ||
        dock.getParent() != null || dock.title.isBlank() || EditorInterface.getDockByName(dock.title) != null ||
        initial.layout !in dock.availableLayouts
    ) return null
    val originalSlot = dock.defaultSlot
    dock.defaultSlot = slot
    addDock(dock)
    val parent = dock.getParent()
    if (parent == null) {
        removeDock(dock)
        if (dockPlacement(originalSlot) != null) dock.defaultSlot = originalSlot
        return null
    }
    return EditorDockMount(instanceId, dock.instanceId, parent.instanceId, initial, onRelocated)
}

private fun dockPlacement(slot: EditorDock.DockSlot): EditorDockPlacement? {
    val layout = when (slot.value) {
        in EditorDock.DockSlot.LEFT_UL.value..EditorDock.DockSlot.RIGHT_BR.value -> EditorDock.DockLayout.VERTICAL
        in EditorDock.DockSlot.BOTTOM.value..EditorDock.DockSlot.BOTTOM_R.value -> EditorDock.DockLayout.HORIZONTAL
        EditorDock.DockSlot.MAIN_SCREEN.value -> EditorDock.DockLayout.MAIN_SCREEN
        else -> return null
    }
    return EditorDockPlacement(slot, layout)
}
