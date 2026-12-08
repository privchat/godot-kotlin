package test.project

import godot.api.ArrayMesh
import godot.api.ImporterMesh
import godot.api.MeshDataTool
import godot.api.SurfaceTool
import godot.api.Mesh
import godot.api.Resource
import godot.scripting.Export
import godot.scripting.PackedArray
import godot.scripting.PackedInt32Array
import godot.scripting.Vector3

class KotlinNamedMeshIndices : Resource() {
    @Export var namedIndices: Map<String, PackedInt32Array> = mapOf()

    fun echo_indices(input: Map<String, PackedInt32Array>): Map<String, PackedInt32Array> = input

    fun apply_indices(mesh: ArrayMesh, name: String): Boolean {
        val indices = namedIndices[name]?.values ?: return false
        val vertices = listOf(
            Vector3(0.0, 0.0, 0.0), Vector3(3.0, 0.0, 0.0),
            Vector3(3.0, 2.0, 0.0), Vector3(0.0, 2.0, 0.0),
        )
        if (indices.isEmpty() || indices.size % 3 != 0 || indices.any { it !in vertices.indices }) return false
        val arrays = MutableList<Any?>(Mesh.ArrayType.MAX.value.toInt()) { null }
        arrays[Mesh.ArrayType.VERTEX.value.toInt()] = PackedArray.vector3(vertices)
        arrays[Mesh.ArrayType.INDEX.value.toInt()] = PackedArray.int32(indices.map(Int::toLong))
        val before = mesh.getSurfaceCount()
        mesh.addSurfaceFromArrays(Mesh.PrimitiveType.TRIANGLES, arrays)
        return mesh.getSurfaceCount() == before + 1
    }

    fun edit_mesh(mesh: ArrayMesh, importer: ImporterMesh, data: MeshDataTool, tool: SurfaceTool): Long {
        mesh.surfaceSetName(0L, "surface")
        importer.setSurfaceName(0L, "imported")
        if (data.createFromSurface(mesh, 0L).value != 0L) return 0L
        data.setVertex(0L, Vector3(-1.0, 0.0, 0.0))
        tool.begin(Mesh.PrimitiveType.TRIANGLES)
        tool.setSmoothGroup(UInt.MAX_VALUE.toLong())
        tool.addVertex(Vector3(0.0, 0.0, 0.0))
        tool.addVertex(Vector3(1.0, 0.0, 0.0))
        tool.addVertex(Vector3(0.0, 1.0, 0.0))
        tool.addIndex(0L)
        tool.addIndex(1L)
        tool.addIndex(2L)
        return meshState(mesh, importer, data, tool)
    }

    fun refuses_mesh_widths(mesh: ArrayMesh, importer: ImporterMesh, data: MeshDataTool, tool: SurfaceTool): Boolean {
        val above = 1L shl 32
        val below = -above
        val refused = listOf<() -> Unit>(
            { mesh.surfaceRemove(above) },
            { mesh.surfaceSetName(below, "wrong surface") },
            { mesh.surfaceGetArrays(above) },
            { importer.setSurfaceName(above, "wrong importer surface") },
            { importer.getSurfaceArrays(below) },
            { data.createFromSurface(mesh, above) },
            { data.setVertex(below, Vector3(2.0, 2.0, 2.0)) },
            { data.getFaceVertex(0L, above) },
            { tool.createFrom(mesh, below) },
            { tool.addIndex(above) },
            { tool.setSmoothGroup(-1L) },
            { tool.setSmoothGroup(above) },
        ).all { call -> runCatching(call).exceptionOrNull() is IllegalArgumentException }
        return refused && meshState(mesh, importer, data, tool) == 15L
    }

    private fun meshState(mesh: ArrayMesh, importer: ImporterMesh, data: MeshDataTool, tool: SurfaceTool): Long {
        var result = 0L
        if (mesh.getSurfaceCount() == 1L && mesh.surfaceGetName(0L) == "surface" &&
            mesh.surfaceGetArrays(0L)[Mesh.ArrayType.INDEX.value.toInt()] == listOf(0L, 1L, 2L, 0L, 2L, 3L)) result += 1L
        if (importer.getSurfaceName(0L) == "imported" &&
            importer.getSurfacePrimitiveType(0L) == Mesh.PrimitiveType.TRIANGLES) result += 2L
        if (data.getVertex(0L) == Vector3(-1.0, 0.0, 0.0) && data.getFaceVertex(0L, 0L) == 0L) result += 4L
        if (tool.commitToArrays()[Mesh.ArrayType.INDEX.value.toInt()] == listOf(0L, 1L, 2L)) result += 8L
        return result
    }

    fun oversized_indices(): Map<String, PackedInt32Array> =
        mapOf("too-many" to PackedInt32Array(List(16_385) { it }))
}
