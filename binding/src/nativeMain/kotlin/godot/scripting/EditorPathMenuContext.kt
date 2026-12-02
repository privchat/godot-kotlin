package godot.scripting

import godot.api.Resource
import godot.api.Thread
import godot.binding.NodeAccess

/** Paths used by the native scene-tab, script-document and FileSystem creation menus. */
sealed interface EditorPathMenuContext {
    data class SceneTab internal constructor(val scenePath: String) : EditorPathMenuContext

    class ScriptDocument internal constructor(val path: String, private val resourceId: Long) : EditorPathMenuContext {
        /** The borrowed resource for this document, if the editor still has it. Help tabs have no resource. */
        val selectedResource: Resource?
            get() = if (Thread.isMainThread() && NodeAccess.isClassOf(resourceId, "Resource")) Resource.wrap(resourceId) else null
    }

    data class FileCreation internal constructor(val baseDirectory: String, val needsPrefix: Boolean) : EditorPathMenuContext
}
