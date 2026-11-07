// Matrix 3.9 (P5-188) — the editor plugin that registers the Kotlin scene-format importer through the standard addon
// entry: `_enter_tree` creates an EditorSceneFormatImporter (a reference this instance owns), attaches
// kotlin_scene_importer.kt and hands it to `add_scene_format_importer_plugin`; `_exit_tree` removes and releases it.
package test.project

import godot.api.EditorPlugin
import godot.api.ResourceLoader
import godot.api.asEditorSceneFormatImporter
import godot.api.setScript
import godot.scripting.Godot
import godot.scripting.RefCounted
import godot.scripting.Tool

@Tool
class KotlinSceneImporterHost : EditorPlugin() {
    private var importer: RefCounted? = null

    override fun _enter_tree() {
        val made = Godot.instantiateRef("EditorSceneFormatImporter", this)
        val script = requireNotNull(ResourceLoader.load(this, "res://scripts/kotlin_scene_importer.kt"))
        made.setScript(script)
        script.release()
        addSceneFormatImporterPlugin(made.asEditorSceneFormatImporter())
        importer = made
        PipelineLog.note("scene-host:enter")
    }

    override fun _exit_tree() {
        importer?.let { removeSceneFormatImporterPlugin(it.asEditorSceneFormatImporter()); it.release() }
        importer = null
        PipelineLog.note("scene-host:exit")
    }

    fun kotlin_state(): String = "script=KotlinSceneImporterHost"
}
