package test.project

import godot.api.MeshLibrary
import godot.api.Resource
import godot.api.Shape3D
import godot.scripting.Node
import godot.scripting.getItemShapes

class KotlinHandwrittenIntegerWidths : Resource() {
    fun handwritten_integer_widths(parent: Node, library: MeshLibrary, expectedShape: Shape3D): Boolean {
        fun exactShape(id: Long): Boolean {
            val rows = library.getItemShapes(this, id)
            try {
                val row = rows.singleOrNull() ?: return false
                return row.resource.instanceId == expectedShape.instanceId &&
                    row.transform.origin.x == 0.125
            } finally {
                rows.forEach { it.resource.release() }
            }
        }

        val initial = parent.getChild(0).name == "Regular" &&
            parent.getChild2D(-1, true).name == "Back" && exactShape(11)
        val overflow = 0x1_0000_0000L
        val refused = listOf<() -> Any?>(
            { parent.getChild(overflow) },
            { parent.getChild(-overflow, includeInternal = true) },
            { parent.getChild2D(overflow - 1, includeInternal = true) },
            { exactShape(overflow + 11) },
            { exactShape(-overflow + 11) },
        ).map { operation ->
            try {
                operation()
                false
            } catch (_: IllegalArgumentException) {
                true
            }
        }.all { it }
        return initial && refused && parent.getChild(-1, false).name == "Regular" && exactShape(11)
    }
}
