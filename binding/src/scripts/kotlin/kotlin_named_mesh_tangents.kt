package test.project

import godot.api.ImporterMesh
import godot.api.Mesh
import godot.api.Resource
import godot.scripting.Export
import godot.scripting.PackedArray
import godot.scripting.PackedVector4Array
import godot.scripting.Vector3
import godot.scripting.Vector4

class KotlinNamedMeshTangents : Resource() {
    @Export var namedTangents: Map<String, PackedVector4Array> = mapOf()

    fun echo_tangents(input: Map<String, PackedVector4Array>): Map<String, PackedVector4Array> = input

    fun append_surface(target: ImporterMesh, name: String): Boolean {
        val tangents = namedTangents[name]?.values ?: return false
        if (tangents.size != 3 || tangents.any { !validTangent(it) }) return false
        val arrays = MutableList<Any?>(Mesh.ArrayType.MAX.value.toInt()) { null }
        arrays[Mesh.ArrayType.VERTEX.value.toInt()] = PackedArray.vector3(listOf(
            Vector3(0.0, 0.0, 0.0), Vector3(2.0, 0.0, 0.0), Vector3(0.0, 2.0, 0.0),
        ))
        arrays[Mesh.ArrayType.NORMAL.value.toInt()] = PackedArray.vector3(List(3) { Vector3(0.0, 0.0, 1.0) })
        arrays[Mesh.ArrayType.TANGENT.value.toInt()] = PackedArray.float32(tangents.flatMap { listOf(it.x, it.y, it.z, it.w) })
        val before = target.getSurfaceCount()
        target.addSurface(Mesh.PrimitiveType.TRIANGLES, arrays, name = name)
        return target.getSurfaceCount() == before + 1
    }

    fun invalid_tangents(): Map<String, PackedVector4Array> =
        mapOf("overflow" to PackedVector4Array(listOf(Vector4(Double.MAX_VALUE, 0.0, 0.0, 1.0))))

    private fun validTangent(value: Vector4): Boolean =
        value.z == 0.0 && (value.w == 1.0 || value.w == -1.0) &&
            kotlin.math.abs(value.x * value.x + value.y * value.y - 1.0) < 0.000_01
}
