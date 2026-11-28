package test.project

import godot.api.BoxMesh
import godot.scripting.Color
import godot.scripting.PackedByteArray
import godot.scripting.PackedColorArray
import godot.scripting.PackedFloat32Array
import godot.scripting.PackedInt32Array
import godot.scripting.PackedVector2Array
import godot.scripting.PackedVector3Array
import godot.scripting.PrimitiveMeshArrays
import godot.scripting.PrimitiveMeshSkin
import godot.scripting.Vector2
import godot.scripting.Vector3

class KotlinPrimitiveMeshProbe : BoxMesh() {
    private var width = 2.0
    private var calls = 0L
    private var invalidIndex = false
    private var invalidTangents = false
    private var skinInfluences = 0
    private var skinFault = 0
    private var customMask = 0
    private var customFault = 0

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

    fun kotlin_set_skin_influences(value: Int) {
        skinInfluences = value
    }

    fun kotlin_set_skin_fault(value: Int) {
        skinFault = value
    }

    fun kotlin_set_custom_mask(value: Int) {
        customMask = value
    }

    fun kotlin_set_custom_fault(value: Int) {
        customFault = value
    }

    private fun customChannel(slot: Int): PackedByteArray? {
        if ((customMask and (1 shl slot)) == 0) return null
        val size = when {
            customFault == 1 && slot == 0 -> 15
            customFault == 2 && slot == 2 -> 17
            customFault == 3 && slot == 3 -> 0
            else -> 16
        }
        return PackedByteArray(List(size) { index -> (slot * 51 + index * 73).toUByte() })
    }

    private fun skin(): PrimitiveMeshSkin? {
        if (skinInfluences == 0) return null
        val count = 4 * skinInfluences
        val bones = MutableList(count) { if (it == count - 1) 65535 else it }
        val weights = MutableList(count) { index ->
            when (index % skinInfluences) {
                0 -> 0.75f
                skinInfluences - 1 -> 0.25f
                else -> 0.0f
            }
        }
        when (skinFault) {
            1 -> bones.removeAt(bones.lastIndex)
            2 -> weights.removeAt(weights.lastIndex)
            3 -> bones[0] = -1
            4 -> bones[0] = 65536
            5 -> weights[0] = Float.NaN
            6 -> weights[0] = Float.POSITIVE_INFINITY
            7 -> weights[0] = -0.125f
            8 -> weights[0] = 1.125f
        }
        return PrimitiveMeshSkin(PackedInt32Array(bones), PackedFloat32Array(weights))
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
            skin = skin(),
            custom0 = customChannel(0),
            custom1 = customChannel(1),
            custom2 = customChannel(2),
            custom3 = customChannel(3),
            secondaryUvs = PackedVector2Array(listOf(
                Vector2(0.0, 0.0), Vector2(0.5, 0.0), Vector2(0.5, 0.5), Vector2(0.0, 0.5),
            )),
        )
    }

    fun kotlin_state(): String = "script=KotlinPrimitiveMeshProbe"
}
