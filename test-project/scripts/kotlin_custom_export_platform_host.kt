package test.project

import godot.api.EditorPlugin
import godot.api.ResourceLoader
import godot.api.asEditorExportPlatform
import godot.api.setScript
import godot.scripting.Godot
import godot.scripting.RefCounted
import godot.scripting.Tool

@Tool
class KotlinCustomExportPlatformHost : EditorPlugin() {
    private var platform: RefCounted? = null

    override fun _enter_tree() {
        val created = Godot.instantiateRef("EditorExportPlatformExtension", this)
        try {
            val script = requireNotNull(ResourceLoader.load(this, "res://scripts/kotlin_custom_export_platform.kt"))
            try {
                created.setScript(script)
            } finally {
                script.release()
            }
            addExportPlatform(created.asEditorExportPlatform())
            platform = created
        } finally {
            if (platform == null) created.release()
        }
        PipelineLog.note("custom_platform:register:${created.instanceId}")
    }

    override fun _exit_tree() {
        val registered = platform ?: return
        platform = null
        try {
            removeExportPlatform(registered.asEditorExportPlatform())
        } finally {
            registered.release()
        }
        PipelineLog.note("custom_platform:unregister")
    }

    fun kotlin_state(): String = "script=KotlinCustomExportPlatformHost"
}
