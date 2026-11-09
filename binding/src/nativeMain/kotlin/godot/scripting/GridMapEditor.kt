package godot.scripting

import godot.api.EditorInterface
import godot.api.Engine
import godot.api.GridMapEditorPlugin
import godot.api.Thread
import godot.api.asGridMapEditorPluginOrNull
import godot.api.getChildren

/**
 * Borrow the built-in GridMap editor on the editor main thread. Godot 4.8 places it
 * next to the editor base control. A missing or ambiguous match returns null.
 * The editor owns the plugin and its lifetime.
 */
fun findGridMapEditorPlugin(): GridMapEditorPlugin? {
    if (!Thread.isMainThread() || !Engine.isEditorHint()) return null
    val editor = EditorInterface.getBaseControl()?.parent ?: return null
    val plugin = editor.getChildren().filterIsInstance<GodotObject>()
        .singleOrNull { it.className == "GridMapEditorPlugin" }
    return plugin?.asGridMapEditorPluginOrNull()
}
