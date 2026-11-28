package test.project

import godot.api.ArrayMesh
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

    fun oversized_indices(): Map<String, PackedInt32Array> =
        mapOf("too-many" to PackedInt32Array(List(16_385) { it }))
}
