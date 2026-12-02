package test.project

import godot.api.Resource
import godot.api.asPolygon2DOrNull
import godot.scripting.Export
import godot.scripting.Node
import godot.scripting.NodePath
import godot.scripting.PackedColorArray
import godot.scripting.PackedVector2Array
import godot.scripting.Vector2

class KotlinPathKeyedPackedPolygons : Resource() {
    @Export var outlines: Map<NodePath, PackedVector2Array> = mapOf()
    @Export var vertexColors: Map<NodePath, PackedColorArray> = mapOf()

    fun echo_outlines(input: Map<NodePath, PackedVector2Array>): Map<NodePath, PackedVector2Array> = input
    fun echo_vertexColors(input: Map<NodePath, PackedColorArray>): Map<NodePath, PackedColorArray> = input

    fun apply_polygons(root: Node): Boolean {
        if (outlines.isEmpty() || outlines.keys != vertexColors.keys) return false
        val resolved = mutableSetOf<Long>()
        val values = outlines.map { (path, outline) ->
            val text = path.path
            if (text.isEmpty() || text.startsWith('/') || ':' in text || ".." in text.split('/')) return false
            val target = root.getNodeOrNull(path)?.asPolygon2DOrNull() ?: return false
            val colors = vertexColors.getValue(path).values
            if (!resolved.add(target.instanceId) || outline.values.size < 3 ||
                (colors.isNotEmpty() && colors.size != outline.values.size)
            ) return false
            Triple(target, outline.values, colors)
        }
        for ((target, outline, colors) in values) {
            target.setPolygon(outline)
            target.setVertexColors(colors)
        }
        return true
    }

    fun normalized_collision(): Map<NodePath, PackedVector2Array> = mapOf(
        NodePath("Left/Shape") to PackedVector2Array(listOf(Vector2(0.0, 0.0))),
        NodePath("Left//Shape") to PackedVector2Array(listOf(Vector2(1.0, 1.0))),
    )
}
