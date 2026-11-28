package test.project

import godot.api.PrimitiveMesh
import godot.scripting.PackedInt32Array
import godot.scripting.PackedVector3Array
import godot.scripting.PrimitiveMeshArrays
import godot.scripting.Vector3

// Deliberately declares the common base. The active Godot resource chooses the topology.
class KotlinPointMeshProbe : PrimitiveMesh() {
    private var mode = 0
    private var calls = 0

    fun kotlin_set_point_mode(value: Int) {
        mode = value
    }

    fun kotlin_point_calls(): Int = calls

    fun kotlin_point_boundary_probe(): Boolean = true

    fun kotlin_state(): String = "script=KotlinPointMeshProbe"

    fun _create_mesh_array(): PrimitiveMeshArrays {
        calls += 1
        val points = when (mode) {
            1, 4 -> listOf(Vector3(2.0, 3.0, 4.0), Vector3(5.0, 7.0, 9.0))
            2 -> emptyList()
            else -> listOf(Vector3(2.0, 3.0, 4.0))
        }
        val indices = when (mode) {
            1, 4 -> PackedInt32Array(listOf(1, 0))
            3 -> PackedInt32Array(listOf(1))
            else -> null
        }
        return PrimitiveMeshArrays(
            vertices = PackedVector3Array(points),
            normals = if (mode == 4) PackedVector3Array(List(points.size) { Vector3(0.0, 0.0, 1.0) }) else null,
            indices = indices,
        )
    }
}
