package godot.scripting

import godot.api.CanvasItem
import godot.api.EditorInterface
import godot.api.EditorProperty
import godot.api.Engine
import godot.api.Thread
import godot.api.getParent
import godot.api.isAncestorOf
import godot.api.isQueuedForDeletion
import godot.binding.NodeAccess

/** A stock context action on a 2D canvas or Inspector row. Object handles are borrowed. */
sealed interface EditorObjectMenuContext {
    class Canvas internal constructor(
        val mousePosition: Vector2, private val rootId: Long, private val itemIds: List<Long>,
    ) : EditorObjectMenuContext {
        /** Resolve the whole native hit list, preserving order. A missing or detached hit invalidates the list. */
        val hoveredItems: List<CanvasItem>?
            get() {
                if (!Thread.isMainThread() || !Engine.isEditorHint()) return null
                if (itemIds.isEmpty()) return emptyList()
                val root = EditorInterface.getEditedSceneRoot()?.takeIf { it.instanceId == rootId } ?: return null
                return itemIds.map { id ->
                    if (!NodeAccess.isClassOf(id, "CanvasItem")) return null
                    val item = CanvasItem.wrap(id)
                    if (!item.isInsideTree || item.isQueuedForDeletion() ||
                        (id != rootId && !root.isAncestorOf(item))
                    ) return null
                    item
                }
            }
    }

    class InspectorProperty internal constructor(
        val propertyName: StringName, private val rowId: Long, private val targetId: Long,
    ) : EditorObjectMenuContext {
        /** Resolve the original row only while its Inspector still edits the same object and property. */
        val row: EditorProperty?
            get() {
                if (!Thread.isMainThread() || !Engine.isEditorHint() || !NodeAccess.isAlive(targetId) ||
                    !NodeAccess.isClassOf(rowId, "EditorProperty")
                ) return null
                val control = EditorProperty.wrap(rowId)
                if (!control.isInsideTree || control.isQueuedForDeletion() || control.getEditedProperty() != propertyName ||
                    inspectorTarget(rowId, "EditorProperty") != targetId
                ) return null
                var parent = control.getParent()
                while (parent != null && !NodeAccess.isClassOf(parent.instanceId, "EditorInspector")) {
                    parent = parent.getParent()
                }
                val inspector = parent ?: return null
                return control.takeIf { inspectorTarget(inspector.instanceId, "EditorInspector") == targetId }
            }

        val editedObject: GodotObject? get() = row?.let { GodotObject.wrap(targetId) }
    }
}
