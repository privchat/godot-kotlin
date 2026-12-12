// Matrix 3.9 (P5-177) — an EditorNode3DGizmoPlugin in Kotlin, registered by kotlin_gizmo_host.kt. The engine asks
// `_get_gizmo_name` when the plugin joins the 3D editor's gizmo menu, `_has_gizmo` for each Node3D of the edited scene
// that requests gizmos (yes only for nodes named KotlinGizmoTarget*: the engine then makes the gizmo itself, the
// default `_create_gizmo` path), and `_redraw` whenever that node's gizmos update. `_redraw` draws two lines whose
// length is the node's current scale.x, with the material the host created, and notes what it drew.
package test.project

import godot.api.EditorNode3DGizmoPlugin
import godot.api.asEditorNode3DGizmo
import godot.api.asNode3DOrNull
import godot.scripting.GodotObject
import godot.scripting.Tool
import godot.scripting.Vector2
import godot.scripting.Vector3

@Tool
class KotlinGizmoPlugin : EditorNode3DGizmoPlugin() {
    private val fixtureHandleId = 17

    fun _get_gizmo_name(): String {
        PipelineLog.note("gizmo:name")
        return "KotlinGizmo"
    }

    fun _has_gizmo(node: GodotObject?): Boolean {
        val name = node?.asNode3DOrNull()?.name.orEmpty()
        val has = name.startsWith("KotlinGizmoTarget") || name.startsWith("KotlinGizmoDrag")
        if (has || name.startsWith("PlainNode")) PipelineLog.note("gizmo:has:$name=$has")
        return has
    }

    fun _redraw(gizmo: GodotObject?) {
        val g = requireNotNull(gizmo).asEditorNode3DGizmo()
        g.clear()
        val node = g.getNode3d()
        val length = node?.scale?.x ?: 0.0
        val lines = listOf(Vector3(0.0, 0.0, 0.0), Vector3(length, 0.0, 0.0), Vector3(0.0, 0.0, 0.0), Vector3(0.0, length, 0.0))
        val material = getMaterial(this, "kotlin_lines", g)
        if (material != null) {
            g.addLines(lines, material)
            material.release()
        }
        if (node?.name?.startsWith("KotlinGizmoDrag") == true) {
            val handleMaterial = getMaterial(this, "kotlin_handles", g)
            if (handleMaterial != null) {
                g.addHandles(listOf(Vector3(0.0, 1.5, 0.0)), handleMaterial, listOf(fixtureHandleId.toLong()))
                handleMaterial.release()
            }
        }
        PipelineLog.note("gizmo:redraw:${node?.name} length=$length segments=${lines.size / 2} material=${material != null} selected=${g.isSelected()}")
    }

    fun _get_handle_value(gizmo: GodotObject?, id: Int, secondary: Boolean): Any? {
        if (id != fixtureHandleId || secondary) return null
        return gizmo?.asEditorNode3DGizmo()?.getNode3d()?.scale?.x
    }

    fun _set_handle(gizmo: GodotObject?, id: Int, secondary: Boolean, camera: GodotObject?, point: Vector2) {
        if (id != fixtureHandleId || secondary || camera == null || !point.x.isFinite()) return
        val node = gizmo?.asEditorNode3DGizmo()?.getNode3d() ?: return
        val scale = node.scale
        node.scale = Vector3((point.x / 100.0).coerceIn(0.2, 20.0), scale.y, scale.z)
        PipelineLog.note("gizmo:drag:$id")
    }

    fun _commit_handle(gizmo: GodotObject?, id: Int, secondary: Boolean, restore: Any?, cancel: Boolean) {
        if (id != fixtureHandleId || secondary || restore !is Double) return
        val node = gizmo?.asEditorNode3DGizmo()?.getNode3d() ?: return
        if (cancel) {
            val scale = node.scale
            node.scale = Vector3(restore, scale.y, scale.z)
        }
        PipelineLog.note("gizmo:commit:$id cancel=$cancel")
    }

    fun kotlin_state(): String = "script=KotlinGizmoPlugin"
}
