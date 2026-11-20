package test.project

import godot.api.BoxMesh
import godot.scripting.Color
import godot.scripting.PackedColorArray
import godot.scripting.PackedFloat32Array
import godot.scripting.PackedInt32Array
import godot.scripting.PackedVector2Array
import godot.scripting.PackedVector3Array
import godot.scripting.PrimitiveMeshArrays
import godot.scripting.Vector2
import godot.scripting.Vector3

class KotlinPrimitiveMeshProbe : BoxMesh() {
    private var width = 2.0
    private var calls = 0L
    private var invalidIndex = false
    private var invalidTangents = false

    fun kotlin_set_width(value: Double) {
        width = value
    }

    fun kotlin_mesh_calls(): Long = calls

    fun kotlin_set_invalid_index(value: Boolean) {
        invalidIndex = value
    }

    fun kotlin_set_invalid_tangents(value: Boolean) {
        invalidTangents = value
    }

    fun _create_mesh_array(): PrimitiveMeshArrays {
        calls += 1
        return PrimitiveMeshArrays(
            vertices = PackedVector3Array(listOf(
                Vector3(0.0, 0.0, 0.0), Vector3(width, 0.0, 0.0),
                Vector3(width, 3.0, 0.0), Vector3(0.0, 3.0, 0.0),
            )),
            normals = PackedVector3Array(List(4) { Vector3(0.0, 0.0, 1.0) }),
            uvs = PackedVector2Array(listOf(Vector2(0.0, 0.0), Vector2(1.0, 0.0), Vector2(1.0, 1.0), Vector2(0.0, 1.0))),
            indices = PackedInt32Array(listOf(0, 1, 2, 0, 2, if (invalidIndex) 4 else 3)),
            tangents = PackedFloat32Array(List(if (invalidTangents) 15 else 16) { index ->
                if (index % 4 == 0 || index % 4 == 3) 1.0f else 0.0f
            }),
            colors = PackedColorArray(listOf(
                Color(1.0, 0.0, 0.0, 1.0), Color(0.0, 1.0, 0.0, 1.0),
                Color(0.0, 0.0, 1.0, 1.0), Color(1.0, 1.0, 1.0, 1.0),
            )),
            secondaryUvs = PackedVector2Array(listOf(
                Vector2(0.0, 0.0), Vector2(0.5, 0.0), Vector2(0.5, 0.5), Vector2(0.0, 0.5),
            )),
        )
    }

    fun kotlin_state(): String = "script=KotlinPrimitiveMeshProbe"
}
