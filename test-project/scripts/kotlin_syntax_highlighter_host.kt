package test.project

import godot.api.EditorInterface
import godot.api.EditorPlugin
import godot.api.ResourceLoader
import godot.api.asEditorSyntaxHighlighter
import godot.api.setScript
import godot.scripting.Godot
import godot.scripting.RefCounted
import godot.scripting.Tool

@Tool
class KotlinSyntaxHighlighterHost : EditorPlugin() {
    private var highlighter: RefCounted? = null

    override fun _enter_tree() {
        val registered = Godot.instantiateRef("EditorSyntaxHighlighter", this)
        val script = requireNotNull(ResourceLoader.load(this, "res://scripts/kotlin_syntax_highlighter.kt"))
        registered.setScript(script)
        script.release()
        requireNotNull(EditorInterface.getScriptEditor()).registerSyntaxHighlighter(registered.asEditorSyntaxHighlighter())
        highlighter = registered
        PipelineLog.note("highlight:register:${registered.instanceId}")
    }

    override fun _exit_tree() {
        highlighter?.let {
            requireNotNull(EditorInterface.getScriptEditor()).unregisterSyntaxHighlighter(it.asEditorSyntaxHighlighter())
            it.release()
        }
        highlighter = null
        PipelineLog.note("highlight:unregister")
    }

    fun kotlin_state(): String = "script=KotlinSyntaxHighlighterHost"
}
