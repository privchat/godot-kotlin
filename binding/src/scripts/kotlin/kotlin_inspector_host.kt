// Matrix 3.9 (P5-172) — the editor plugin that registers kotlin_inspector_probe.kt: on entering the tree it creates an
// EditorInspectorPlugin (a reference counted object this instance owns), attaches the Kotlin script to it and hands it
// to `add_inspector_plugin`; on leaving it calls `remove_inspector_plugin` and releases its reference, so the inspector
// plugin (and its Kotlin script instance) die with the editor plugin.
package test.project

import godot.api.EditorInspectorPlugin
import godot.api.EditorPlugin
import godot.api.ResourceLoader
import godot.api.asEditorInspectorPlugin
import godot.api.setScript
import godot.scripting.Godot
import godot.scripting.RefCounted
import godot.scripting.Tool

@Tool
class KotlinInspectorHost : EditorPlugin() {
    private var held: RefCounted? = null

    override fun _enter_tree() {
        val made = Godot.instantiateRef("EditorInspectorPlugin", this)
        val script = requireNotNull(ResourceLoader.load(this, "res://scripts/kotlin_inspector_probe.kt"))
        made.setScript(script)
        script.release()
        addInspectorPlugin(made.asEditorInspectorPlugin())
        held = made
    }

    override fun _exit_tree() {
        held?.let { made ->
            removeInspectorPlugin(made.asEditorInspectorPlugin())
            made.release()
        }
        held = null
    }

    fun kotlin_state(): String = "script=KotlinInspectorHost held=${held?.ownsReference}"
}
