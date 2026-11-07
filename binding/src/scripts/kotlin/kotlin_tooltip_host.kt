package test.project

import godot.api.EditorInterface
import godot.api.EditorPlugin
import godot.api.ResourceLoader
import godot.api.asEditorResourceTooltipPlugin
import godot.api.setScript
import godot.scripting.Godot
import godot.scripting.RefCounted
import godot.scripting.Tool

@Tool
class KotlinTooltipHost : EditorPlugin() {
    private var tooltip: RefCounted? = null

    override fun _enter_tree() {
        val dock = requireNotNull(EditorInterface.getFileSystemDock())
        val script = requireNotNull(ResourceLoader.load(this, "res://scripts/kotlin_tooltip.kt"))
        val made = Godot.instantiateRef("EditorResourceTooltipPlugin", this)
        made.setScript(script)
        script.release()
        dock.addResourceTooltipPlugin(made.asEditorResourceTooltipPlugin())
        tooltip = made
        PipelineLog.note("tooltip-host:enter")
    }

    override fun _exit_tree() {
        tooltip?.let {
            EditorInterface.getFileSystemDock()?.removeResourceTooltipPlugin(it.asEditorResourceTooltipPlugin())
            it.release()
        }
        tooltip = null
        PipelineLog.note("tooltip-host:exit")
    }

    fun kotlin_state(): String = "script=KotlinTooltipHost"
}
