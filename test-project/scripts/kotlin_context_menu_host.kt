// Matrix 3.9 (P5-201) — the editor plugin that registers the Kotlin context-menu plugin through the standard addon
// entry: `_enter_tree` creates an EditorContextMenuPlugin (a reference this instance owns), attaches kotlin_context_menu.kt
// and hands it to `add_context_menu_plugin` for the FileSystem slot; `_exit_tree` removes and releases it.
package test.project

import godot.api.EditorContextMenuPlugin
import godot.api.EditorPlugin
import godot.api.ResourceLoader
import godot.api.asEditorContextMenuPlugin
import godot.api.setScript
import godot.scripting.Godot
import godot.scripting.RefCounted
import godot.scripting.Tool

@Tool
class KotlinContextMenuHost : EditorPlugin() {
    private var plugin: RefCounted? = null

    override fun _enter_tree() {
        val made = Godot.instantiateRef("EditorContextMenuPlugin", this)
        val script = requireNotNull(ResourceLoader.load(this, "res://scripts/kotlin_context_menu.kt"))
        made.setScript(script)
        script.release()
        addContextMenuPlugin(EditorContextMenuPlugin.ContextMenuSlot.FILESYSTEM, made.asEditorContextMenuPlugin())
        plugin = made
        PipelineLog.note("ctx-host:enter")
        PipelineLog.note("ctx-host:id:${made.instanceId}")
    }

    override fun _exit_tree() {
        plugin?.let { removeContextMenuPlugin(it.asEditorContextMenuPlugin()); it.release() }
        plugin = null
        PipelineLog.note("ctx-host:exit")
    }

    fun kotlin_state(): String = "script=KotlinContextMenuHost"
}
