package godot.scripting

import godot.api.EditorInterface
import godot.api.Engine
import godot.api.Thread
import godot.api.isAncestorOf
import godot.api.isQueuedForDeletion
import godot.binding.NodeAccess

/** The top-level selection that the Scene Tree dock used to build or activate its menu. */
class SceneTreeMenuContext internal constructor(private val rootId: Long, private val ids: List<Long>) {
    /**
     * Resolve the complete snapshot on the editor main thread. A changed selection leaves the snapshot intact.
     * A closed scene or a missing, detached or queued-for-deletion node invalidates the entire selection.
     * Returned nodes are borrowed and must be checked again after the current synchronous operation.
     */
    val selectedNodes: List<Node>?
        get() {
            if (!Thread.isMainThread() || !Engine.isEditorHint()) return null
            val root = EditorInterface.getEditedSceneRoot()?.takeIf { it.instanceId == rootId } ?: return null
            return ids.map { id ->
                if (!NodeAccess.isNode(id)) return null
                val node = Node().also { it.instanceId = id }
                if (!node.isInsideTree || node.isQueuedForDeletion() ||
                    (id != rootId && !root.isAncestorOf(node))
                ) return null
                node
            }
        }
}
