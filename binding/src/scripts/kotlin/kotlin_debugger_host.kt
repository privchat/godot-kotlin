// Matrix 3.9 (P5-178) — the editor plugin that registers the Kotlin debugger plugin through the standard addon entry:
// `_enter_tree` creates an EditorDebuggerPlugin (a reference this instance owns), attaches kotlin_debugger_plugin.kt
// and hands it to `add_debugger_plugin`; `_exit_tree` removes it and releases the reference.
package test.project

import godot.api.EditorPlugin
import godot.api.ResourceLoader
import godot.api.asEditorDebuggerPlugin
import godot.api.setScript
import godot.scripting.Godot
import godot.scripting.RefCounted
import godot.scripting.Tool

@Tool
class KotlinDebuggerHost : EditorPlugin() {
    private var plugin: RefCounted? = null

    override fun _enter_tree() {
        val made = Godot.instantiateRef("EditorDebuggerPlugin", this)
        val script = requireNotNull(ResourceLoader.load(this, "res://scripts/kotlin_debugger_plugin.kt"))
        made.setScript(script)
        script.release()
        addDebuggerPlugin(made.asEditorDebuggerPlugin())
        plugin = made
        PipelineLog.note("dbg-host:enter")
    }

    override fun _exit_tree() {
        plugin?.let { removeDebuggerPlugin(it.asEditorDebuggerPlugin()); it.release() }
        plugin = null
        PipelineLog.note("dbg-host:exit")
    }

    fun kotlin_state(): String = "script=KotlinDebuggerHost"
}
