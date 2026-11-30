package test.project

import godot.api.AStar2D
import godot.api.ArrayMesh
import godot.api.Mesh
import godot.api.Resource
import godot.scripting.Export
import godot.scripting.PackedArray
import godot.scripting.PackedInt32Array
import godot.scripting.PackedInt64Array
import godot.scripting.StringName
import godot.scripting.Vector3

class KotlinGroupedIntegerRows : Resource() {
    @Export var namedRoutes: Map<String, List<PackedInt64Array>> = mapOf()

    @Export var routeNames: Map<StringName, List<PackedInt64Array>> = mapOf()
    @Export var indexNames: Map<StringName, List<PackedInt32Array>> = mapOf()

    fun echo_route_names(input: Map<StringName, List<PackedInt64Array>>): Map<StringName, List<PackedInt64Array>> = input
    fun echo_index_names(input: Map<StringName, List<PackedInt32Array>>): Map<StringName, List<PackedInt32Array>> = input

    fun connect_route_name(graph: AStar2D, name: StringName, row: Int): Boolean {
        return connectIds(graph, routeNames[name]?.getOrNull(row)?.values ?: return false)
    }

    fun apply_index_name(mesh: ArrayMesh, name: StringName, row: Int): Boolean {
        return applyIndices(mesh, indexNames[name]?.getOrNull(row)?.values ?: return false)
    }

    fun echo_routes(input: Map<String, List<PackedInt64Array>>): Map<String, List<PackedInt64Array>> = input

    fun connect_route(graph: AStar2D, name: String, row: Int): Boolean {
        return connectIds(graph, namedRoutes[name]?.getOrNull(row)?.values ?: return false)
    }

    private fun connectIds(graph: AStar2D, ids: List<Long>): Boolean {
        if (ids.size < 2 || ids.toSet().size != ids.size ||
            ids.any { it < 0L || !graph.hasPoint(it) || graph.isPointDisabled(it) }
        ) return false
        for (index in 1 until ids.size) graph.connectPoints(ids[index - 1], ids[index], bidirectional = false)
        return true
    }

    @Export var namedIndices: Map<String, List<PackedInt32Array>> = mapOf()

    fun echo_indices(input: Map<String, List<PackedInt32Array>>): Map<String, List<PackedInt32Array>> = input

    fun apply_indices(mesh: ArrayMesh, name: String, row: Int): Boolean {
        return applyIndices(mesh, namedIndices[name]?.getOrNull(row)?.values ?: return false)
    }

    private fun applyIndices(mesh: ArrayMesh, indices: List<Int>): Boolean {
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
}
