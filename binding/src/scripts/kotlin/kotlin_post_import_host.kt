// Matrix 3.9 (P5-197) — the editor plugin that registers the Kotlin scene post-import plugin through the standard addon
// entry: `_enter_tree` creates an EditorScenePostImportPlugin (a reference this instance owns), attaches
// kotlin_post_import_plugin.kt and hands it to `add_scene_post_import_plugin`; `_exit_tree` removes and releases it.
package test.project

import godot.api.EditorPlugin
import godot.api.ResourceLoader
import godot.api.asEditorScenePostImportPlugin
import godot.api.setScript
import godot.scripting.Godot
import godot.scripting.RefCounted
import godot.scripting.Tool

@Tool
class KotlinPostImportHost : EditorPlugin() {
    private var plugin: RefCounted? = null

    override fun _enter_tree() {
        val made = Godot.instantiateRef("EditorScenePostImportPlugin", this)
        val script = requireNotNull(ResourceLoader.load(this, "res://scripts/kotlin_post_import_plugin.kt"))
        made.setScript(script)
        script.release()
        addScenePostImportPlugin(made.asEditorScenePostImportPlugin())
        plugin = made
        PipelineLog.note("post-host:enter")
    }

    override fun _exit_tree() {
        plugin?.let { removeScenePostImportPlugin(it.asEditorScenePostImportPlugin()); it.release() }
        plugin = null
        PipelineLog.note("post-host:exit")
    }

    fun kotlin_state(): String = "script=KotlinPostImportHost"
}
