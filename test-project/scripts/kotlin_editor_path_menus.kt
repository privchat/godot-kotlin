package test.project

import godot.api.EditorContextMenuPlugin
import godot.scripting.Callable
import godot.scripting.EditorPathMenuContext
import godot.scripting.Godot
import godot.scripting.Tool

@Tool
class KotlinEditorPathMenus : EditorContextMenuPlugin() {
    private var action: Callable? = null
    private var listing = ""
    private var activation = ""
    private var calls = 0L

    fun _get_menu_options(data: EditorPathMenuContext) {
        listing = describe(data)
        if (listing.isNotEmpty()) addContextMenuItem("Inspect editor path", inspectPath())
    }

    private fun inspectPath(): Callable = action ?: Godot.makeEditorPathMenuCallable(this) { context ->
        activation = describe(context)
        calls++
    }.also { action = it }

    private fun describe(data: EditorPathMenuContext): String = when (data) {
        is EditorPathMenuContext.SceneTab -> "scene:${data.scenePath}"
        is EditorPathMenuContext.ScriptDocument -> {
            val resource = data.selectedResource
            "document:${data.path}:${resource?.resourcePath.orEmpty()}"
        }
        is EditorPathMenuContext.FileCreation -> "create:${data.baseDirectory}:${data.needsPrefix}"
    }

    fun listed_context(): String = listing
    fun activated_context(): String = activation
    fun action_calls(): Long = calls
}
