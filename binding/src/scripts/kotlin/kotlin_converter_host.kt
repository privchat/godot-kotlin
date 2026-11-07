// Matrix 3.9 (P5-189) — the editor plugin that registers the Kotlin resource conversion plugin through the standard
// addon entry: `_enter_tree` creates an EditorResourceConversionPlugin (a reference this instance owns), attaches
// kotlin_resource_converter.kt and hands it to `add_resource_conversion_plugin`; `_exit_tree` removes and releases it.
package test.project

import godot.api.EditorPlugin
import godot.api.ResourceLoader
import godot.api.asEditorResourceConversionPlugin
import godot.api.setScript
import godot.scripting.Godot
import godot.scripting.RefCounted
import godot.scripting.Tool

@Tool
class KotlinConverterHost : EditorPlugin() {
    private var converter: RefCounted? = null

    override fun _enter_tree() {
        val made = Godot.instantiateRef("EditorResourceConversionPlugin", this)
        val script = requireNotNull(ResourceLoader.load(this, "res://scripts/kotlin_resource_converter.kt"))
        made.setScript(script)
        script.release()
        addResourceConversionPlugin(made.asEditorResourceConversionPlugin())
        converter = made
        PipelineLog.note("convert-host:enter")
    }

    override fun _exit_tree() {
        converter?.let { removeResourceConversionPlugin(it.asEditorResourceConversionPlugin()); it.release() }
        converter = null
        PipelineLog.note("convert-host:exit")
    }

    fun kotlin_state(): String = "script=KotlinConverterHost"
}
