// Matrix 3.9 (P5-181) — the editor plugin that registers the Kotlin translation parser through the standard addon
// entry: `_enter_tree` creates an EditorTranslationParserPlugin (a reference this instance owns), attaches
// kotlin_translation_parser.kt and hands it to `add_translation_parser_plugin`; `_exit_tree` removes and releases it.
package test.project

import godot.api.EditorPlugin
import godot.api.ResourceLoader
import godot.api.asEditorTranslationParserPlugin
import godot.api.setScript
import godot.scripting.Godot
import godot.scripting.RefCounted
import godot.scripting.Tool

@Tool
class KotlinTranslationHost : EditorPlugin() {
    private var parser: RefCounted? = null

    override fun _enter_tree() {
        val made = Godot.instantiateRef("EditorTranslationParserPlugin", this)
        val script = requireNotNull(ResourceLoader.load(this, "res://scripts/kotlin_translation_parser.kt"))
        made.setScript(script)
        script.release()
        addTranslationParserPlugin(made.asEditorTranslationParserPlugin())
        parser = made
        PipelineLog.note("tr-host:enter")
    }

    override fun _exit_tree() {
        parser?.let { removeTranslationParserPlugin(it.asEditorTranslationParserPlugin()); it.release() }
        parser = null
        PipelineLog.note("tr-host:exit")
    }

    fun kotlin_state(): String = "script=KotlinTranslationHost"
}
