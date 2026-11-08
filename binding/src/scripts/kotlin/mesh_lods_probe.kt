package test.project

import godot.api.Material
import godot.api.Mesh
import godot.scripting.MeshLods
import godot.scripting.PackedArray
import godot.scripting.Vector3

class MeshLodsProbe : Mesh() {
    fun kotlin_state(): String = "script=MeshLodsProbe"

    fun _get_surface_count(): Long = 1L

    fun _get_blend_shape_count(): Long = 0L

    fun _surface_get_material(index: Long): Material? = null

    fun _surface_get_blend_shape_arrays(index: Long): Any? = emptyList<Any?>()

    fun _surface_get_format(index: Long): Long = 0L

    fun _surface_get_primitive_type(index: Long): Long = PrimitiveType.TRIANGLES.value

    fun _surface_get_arrays(index: Long): Any? {
        val arrays = MutableList<Any?>(ArrayType.MAX.value.toInt()) { null }
        arrays[ArrayType.VERTEX.value.toInt()] =
            PackedArray.vector3(listOf(Vector3(0.0, 0.0, 0.0), Vector3(2.0, 0.0, 0.0), Vector3(0.0, 3.0, 0.0)))
        arrays[ArrayType.INDEX.value.toInt()] = PackedArray.int32(listOf(0L, 1L, 2L, 0L, 1L, 2L))
        return arrays
    }

    fun _surface_get_lods(index: Long): Any? = MeshLods(mapOf(2.5 to listOf(0L, 1L, 2L)))
}
