package test.project

import godot.api.EditorPlugin
import godot.api.Engine
import godot.api.ResourceLoader
import godot.api.asEditorDebuggerPlugin
import godot.api.setMeta
import godot.api.setScript
import godot.scripting.Godot
import godot.scripting.RefCounted
import godot.scripting.StringName
import godot.scripting.Tool

@Tool
class KotlinDebugPayloadHost : EditorPlugin() {
    private var plugin: RefCounted? = null

    override fun _enter_tree() {
        val created = Godot.instantiateRef("EditorDebuggerPlugin", this)
        val script = requireNotNull(ResourceLoader.load(this, "res://scripts/kotlin_debug_payload.kt"))
        created.setScript(script)
        script.release()
        plugin = created
        addDebuggerPlugin(created.asEditorDebuggerPlugin())
        Engine.setMeta(StringName("debugsnap_plugin"), created.instanceId)
    }

    override fun _exit_tree() {
        plugin?.let {
            removeDebuggerPlugin(it.asEditorDebuggerPlugin())
            it.release()
        }
        plugin = null
    }
}
