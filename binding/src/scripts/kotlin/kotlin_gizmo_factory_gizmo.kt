package test.project

import godot.api.EditorNode3DGizmo
import godot.scripting.Tool

@Tool
class KotlinGizmoFactoryGizmo : EditorNode3DGizmo() {
    private var redraws = 0L
    private var scale = 0.0

    fun _redraw() {
        val node = getNode3d() ?: return
        scale = node.scale.x
        redraws++
    }

    fun observed_scale(): Double = scale
    fun redraw_count(): Long = redraws
}
