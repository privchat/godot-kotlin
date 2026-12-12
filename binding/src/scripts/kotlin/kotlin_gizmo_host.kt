// Matrix 3.9 (P5-177) — the editor plugin that registers the Kotlin 3D gizmo plugin through the standard addon entry:
// `_enter_tree` creates an EditorNode3DGizmoPlugin (a reference this instance owns), attaches kotlin_gizmo_plugin.kt,
// creates its line material and hands it to `add_node_3d_gizmo_plugin`; `_exit_tree` removes it and releases the
// reference. The engine's gizmos keep only a raw pointer to their plugin, so the release is what ends them: the
// plugin's destructor takes its gizmos off their nodes (node_3d_editor_gizmos.cpp, ~EditorNode3DGizmoPlugin).
package test.project

import godot.api.EditorPlugin
import godot.api.ResourceLoader
import godot.api.asEditorNode3DGizmoPlugin
import godot.api.setScript
import godot.scripting.Color
import godot.scripting.Godot
import godot.scripting.RefCounted
import godot.scripting.Tool

@Tool
class KotlinGizmoHost : EditorPlugin() {
    private var plugin: RefCounted? = null

    override fun _enter_tree() {
        val made = Godot.instantiateRef("EditorNode3DGizmoPlugin", this)
        val script = requireNotNull(ResourceLoader.load(this, "res://scripts/kotlin_gizmo_plugin.kt"))
        made.setScript(script)
        script.release()
        val gizmos = made.asEditorNode3DGizmoPlugin()
        gizmos.createMaterial("kotlin_lines", Color(1.0, 0.5, 0.0, 1.0))
        gizmos.createHandleMaterial("kotlin_handles")
        addNode3dGizmoPlugin(gizmos)
        plugin = made
        PipelineLog.note("gizmo-host:enter")
    }

    override fun _exit_tree() {
        plugin?.let { removeNode3dGizmoPlugin(it.asEditorNode3DGizmoPlugin()); it.release() }
        plugin = null
        PipelineLog.note("gizmo-host:exit")
    }

    fun kotlin_state(): String = "script=KotlinGizmoHost"
}
