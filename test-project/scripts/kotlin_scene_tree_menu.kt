package test.project

import godot.api.EditorContextMenuPlugin
import godot.scripting.Callable
import godot.scripting.Godot
import godot.scripting.Node
import godot.scripting.SceneTreeMenuContext
import godot.scripting.Tool

@Tool
class KotlinSceneTreeMenu : EditorContextMenuPlugin() {
    private var action: Callable? = null
    private var saved: SceneTreeMenuContext? = null
    private var listed = ""
    private var activated = ""
    private var visits = 0L

    private fun names(nodes: List<Node>): String = nodes.map { it.name }.sorted().joinToString(",")

    fun _get_menu_options(data: SceneTreeMenuContext) {
        val selection = data.selectedNodes ?: return
        saved = data
        listed = names(selection)
        if (selection.isNotEmpty()) addContextMenuItem("Mark selected nodes", mark())
    }

    private fun mark(): Callable = action ?: Godot.makeSceneTreeMenuCallable(this) { data ->
        val nodes = requireNotNull(data.selectedNodes)
        visits++
        activated = names(nodes)
        for (node in nodes) node.name += "_Marked"
    }.also { action = it }

    fun listed_selection(): String = listed
    fun activated_selection(): String = activated
    fun activation_count(): Long = visits
    fun saved_context_stale(): Boolean = saved != null && saved?.selectedNodes == null
}
