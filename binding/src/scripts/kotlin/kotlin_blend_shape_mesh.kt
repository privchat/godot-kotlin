package test.project

import godot.api.Material
import godot.api.Mesh
import godot.scripting.MeshBlendShapeArrays
import godot.scripting.PackedArray
import godot.scripting.PackedFloat32Array
import godot.scripting.PackedVector3Array
import godot.scripting.StringName
import godot.scripting.Vector3

class KotlinBlendShapeMesh : Mesh() {
    private var testMode = 0L
    private val normals = PackedVector3Array(List(3) { Vector3(0.0, 0.0, 1.0) })
    private val tangents = PackedFloat32Array(List(3) { listOf(1f, 0f, 0f, 1f) }.flatten())
    private val base = triangle(1.0, 0.0)
    private val tall = triangle(3.0, 0.0)
    private val raised = triangle(2.0, 2.0)

    private fun triangle(height: Double, z: Double): PackedVector3Array =
        PackedVector3Array(listOf(Vector3(0.0, 0.0, z), Vector3(2.0, 0.0, z), Vector3(0.0, height, z)))

    fun kotlin_blend_test_mode(mode: Long) {
        testMode = mode
    }

    private var widthSurfaceCount = 1L
    private var widthBlendCount = 2L

    fun kotlin_set_width_counts(surfaces: Long, shapes: Long) {
        widthSurfaceCount = surfaces
        widthBlendCount = shapes
    }

    private var vertexCount = 3L
    private var indexCount = 3L
    private var surfaceFormat = (Mesh.ArrayFormat.FORMAT_BLEND_SHAPE_MASK or Mesh.ArrayFormat.FORMAT_INDEX).value
    private var primitive = Mesh.PrimitiveType.TRIANGLES.value

    fun kotlin_set_surface_values(vertices: Long, indices: Long, format: Long, type: Long) {
        vertexCount = vertices
        indexCount = indices
        surfaceFormat = format
        primitive = type
    }

    fun _get_surface_count(): Long = widthSurfaceCount
    fun _surface_get_array_len(index: Long): Long = if (index == 0L) vertexCount else 0
    fun _surface_get_array_index_len(index: Long): Long = if (index == 0L) indexCount else 0
    fun _surface_get_primitive_type(index: Long): Long = primitive
    fun _surface_get_format(index: Long): Long = if (index == 0L) surfaceFormat else 0
    fun _surface_get_material(index: Long): Material? = null
    fun _surface_get_lods(index: Long): Any? = emptyMap<String, Long>()
    fun _get_blend_shape_count(): Long = widthBlendCount
    fun _get_blend_shape_name(index: Long): StringName =
        StringName(when (index) { 0L -> "Tall"; 1L -> "Raised"; else -> "" })

    fun _surface_get_arrays(index: Long): Any? {
        if (index != 0L) return emptyList<Any?>()
        val fields = MutableList<Any?>(13) { null }
        fields[0] = PackedArray.vector3(base.values)
        fields[1] = PackedArray.vector3(normals.values)
        fields[2] = PackedArray.float32(tangents.values.map { it.toDouble() })
        fields[12] = PackedArray.int32(listOf(0L, 1L, 2L))
        return fields
    }

    fun _surface_get_blend_shape_arrays(index: Long): MeshBlendShapeArrays {
        if (index != 0L) return MeshBlendShapeArrays(0, emptyList())
        val first = MeshBlendShapeArrays.Shape(tall, normals, tangents)
        val second = MeshBlendShapeArrays.Shape(raised, normals, tangents)
        val shapes = when (testMode) {
            1L -> listOf(first, second.copy(vertices = PackedVector3Array(raised.values.take(2))))
            2L -> listOf(first, second.copy(tangents = PackedFloat32Array(tangents.values.dropLast(1))))
            3L -> listOf(first, second.copy(normals = null))
            4L -> listOf(first, second.copy(vertices =
                PackedVector3Array(listOf(Vector3(Double.MAX_VALUE, 0.0, 0.0)) + raised.values.drop(1))))
            5L -> List(129) { first }
            6L -> listOf(first, second.copy(tangents = PackedFloat32Array(List(12) { Float.NaN })))
            else -> listOf(first, second)
        }
        return MeshBlendShapeArrays(3, shapes)
    }
}
