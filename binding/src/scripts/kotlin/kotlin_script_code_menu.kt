package test.project

import godot.api.EditorContextMenuPlugin
import godot.scripting.Callable
import godot.scripting.Godot
import godot.scripting.ScriptCodeMenuContext
import godot.scripting.ScriptCodeSelection
import godot.scripting.Tool

@Tool
class KotlinScriptCodeMenu : EditorContextMenuPlugin() {
    private var saved: ScriptCodeSelection? = null
    private var action: Callable? = null
    private var activations = 0L
    private var replacements = 0L
    private var listed = ""

    fun _get_menu_options(data: ScriptCodeMenuContext) {
        val selection = data.selection() ?: return
        saved = selection
        listed = "${data.filePath}:${selection.fromLine}:${selection.fromColumn}:${selection.toColumn}:${selection.text}"
        addContextMenuItem("Transform selected token", codeAction())
    }

    private fun codeAction(): Callable = action ?: Godot.makeScriptCodeMenuCallable(this) { context ->
        val selection = saved ?: return@makeScriptCodeMenuCallable
        activations++
        if (context.replaceSelection(selection, selection.text.uppercase())) replacements++
    }.also { action = it }

    fun listed_selection(): String = listed
    fun activation_count(): Long = activations
    fun replacement_count(): Long = replacements
}
