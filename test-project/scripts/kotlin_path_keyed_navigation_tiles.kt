package test.project

import godot.api.Resource
import godot.api.asNavigationMesh
import godot.api.asNavigationRegion3DOrNull
import godot.scripting.Export
import godot.scripting.Godot
import godot.scripting.Node
import godot.scripting.NodePath
import godot.scripting.PackedInt32Array
import godot.scripting.PackedVector3Array

class KotlinPathKeyedNavigationTiles : Resource() {
    @Export var tileVertices: Map<NodePath, PackedVector3Array> = mapOf()
    @Export var tilePolygons: Map<NodePath, List<PackedInt32Array>> = mapOf()

    fun echo_tileVertices(input: Map<NodePath, PackedVector3Array>): Map<NodePath, PackedVector3Array> = input
    fun echo_tilePolygons(input: Map<NodePath, List<PackedInt32Array>>): Map<NodePath, List<PackedInt32Array>> = input

    fun apply_tile(root: Node, path: NodePath): Boolean {
        val text = path.path
        if (text.isEmpty() || text.startsWith('/') || ':' in text || ".." in text.split('/')) return false
        val region = root.getNodeOrNull(path)?.asNavigationRegion3DOrNull() ?: return false
        val points = tileVertices[path]?.values ?: return false
        val faces = tilePolygons[path] ?: return false
        if (points.size < 3 || faces.isEmpty() || faces.any { face ->
                val indices = face.values
                indices.size < 3 || indices.toSet().size != indices.size || indices.any { it !in points.indices }
            }
        ) return false

        val owned = Godot.instantiateRef("NavigationMesh", this)
        try {
            val mesh = owned.asNavigationMesh()
            mesh.setVertices(points)
            for (face in faces) mesh.addPolygon(face.values.map(Int::toLong))
            region.setNavigationMesh(mesh)
            return true
        } finally {
            owned.release()
        }
    }

    fun invalid_faces(): Map<NodePath, List<PackedInt32Array>> =
        mapOf(NodePath("tile") to List(257) { PackedInt32Array(emptyList()) })
}
