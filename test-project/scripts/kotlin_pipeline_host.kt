// Matrix 3.9 (P5-174/175) — the editor plugin that registers the Kotlin import and export plugins through the standard
// addon entry: `_enter_tree` creates each (a reference counted object this instance owns), attaches its Kotlin script
// and hands it to `add_import_plugin` / `add_export_plugin`; `_exit_tree` removes both and releases the references.
package test.project

import godot.api.EditorPlugin
import godot.api.ResourceLoader
import godot.api.asEditorExportPlugin
import godot.api.asEditorImportPlugin
import godot.api.setScript
import godot.scripting.Godot
import godot.scripting.RefCounted
import godot.scripting.Tool

@Tool
class KotlinPipelineHost : EditorPlugin() {
    private var importer: RefCounted? = null
    private var exporter: RefCounted? = null

    private fun made(className: String, scriptPath: String): RefCounted {
        val made = Godot.instantiateRef(className, this)
        val script = requireNotNull(ResourceLoader.load(this, scriptPath))
        made.setScript(script)
        script.release()
        return made
    }

    override fun _enter_tree() {
        val imp = made("EditorImportPlugin", "res://scripts/kotlin_import_plugin.kt")
        addImportPlugin(imp.asEditorImportPlugin())
        importer = imp
        val exp = made("EditorExportPlugin", "res://scripts/kotlin_export_plugin.kt")
        addExportPlugin(exp.asEditorExportPlugin())
        exporter = exp
        PipelineLog.note("host:enter")
    }

    override fun _exit_tree() {
        importer?.let { removeImportPlugin(it.asEditorImportPlugin()); it.release() }
        exporter?.let { removeExportPlugin(it.asEditorExportPlugin()); it.release() }
        importer = null
        exporter = null
        PipelineLog.note("host:exit")
    }

    fun kotlin_state(): String = "script=KotlinPipelineHost"
}
