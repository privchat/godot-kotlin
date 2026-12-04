package test.project

import godot.api.ArrayMesh
import godot.api.ImporterMesh
import godot.api.Mesh
import godot.api.SurfaceTool
import godot.api.VariantType
import godot.scripting.Node
import godot.scripting.PackedArray
import godot.scripting.Vector3

class KotlinPackedMeshSurfaces : Node() {
    private val customSlot = Mesh.ArrayType.CUSTOM0.value.toInt()
    private val expected = listOf(0.25, 0.5, 1.5, 2.0, -0.5, 4.0)

    private fun customMatches(slots: List<PackedArray?>): Boolean {
        val custom = slots[customSlot]
        return custom?.variantType == VariantType.PACKED_FLOAT32_ARRAY && custom == expected
    }

    fun transfer(tool: SurfaceTool, replay: SurfaceTool, importer: ImporterMesh, target: ArrayMesh, flags: Long): Boolean {
        val legacy = tool.commitToArrays()[customSlot]
        val first = tool.commitToPackedArrays()
        tool.clear()
        replay.createFromPackedArrays(first)
        val replayed = replay.commitToPackedArrays()
        replay.clear()
        importer.addSurface(Mesh.PrimitiveType.TRIANGLES, replayed, name = "float-custom", flags = flags)
        val stored = importer.getSurfacePackedArrays(0)
        val baked = importer.getMesh(this) ?: return false
        try {
            if (baked.getSurfaceCount() != 1L) return false
            val copied = baked.surfaceGetPackedArrays(0)
            val copiedFlags = baked.surfaceGetFormat(0)
            importer.clear()
            baked.clearSurfaces()
            target.addSurfaceFromArrays(Mesh.PrimitiveType.TRIANGLES, copied, flags = copiedFlags)
            return legacy is List<*> && legacy !is PackedArray && legacy == expected &&
                customMatches(first) && customMatches(replayed) && customMatches(stored) && customMatches(copied)
        } finally {
            baked.release()
        }
    }

    fun reject_invalid(tool: SurfaceTool): Boolean {
        val original = tool.commitToPackedArrays()
        val wrongType = original.toMutableList().apply { this[customSlot] = PackedArray.bytes(List(12) { 0L }) }
        val wrongLength = original.toMutableList().apply { this[customSlot] = PackedArray.float32(listOf(0.5, 1.0)) }
        val overwideIndex = original.toMutableList().apply {
            this[Mesh.ArrayType.INDEX.value.toInt()] = PackedArray.int32(listOf(0, 1, 1L shl 32))
        }
        val bonesSlot = Mesh.ArrayType.BONES.value.toInt()
        val weightsSlot = Mesh.ArrayType.WEIGHTS.value.toInt()
        val validBoneIndices = List(12) { index -> (index % 4).toLong() }
        val skinned = original.toMutableList().apply {
            this[bonesSlot] = PackedArray.int32(validBoneIndices)
            this[weightsSlot] = PackedArray.float32(List(12) { 0.25 })
        }
        val wideBones = listOf(1L shl 32, -(1L shl 32)).map { wide ->
            skinned.toMutableList().apply {
                this[bonesSlot] = PackedArray.int32(listOf(wide) + validBoneIndices.drop(1))
            }
        }
        val overwideFloat = original.toMutableList().apply {
            this[customSlot] = PackedArray.float32(listOf(Double.MAX_VALUE) + expected.drop(1))
        }
        val overwideVector = original.toMutableList().apply {
            this[Mesh.ArrayType.VERTEX.value.toInt()] = PackedArray.vector3(
                listOf(Vector3(Double.MAX_VALUE, 0.0, 0.0), Vector3(1.0, 0.0, 0.0), Vector3(0.0, 1.0, 0.0))
            )
        }
        val rejectedWithoutChange = (listOf(wrongType, wrongLength, overwideIndex, overwideFloat, overwideVector) + wideBones).all {
            runCatching { tool.createFromPackedArrays(it) }.exceptionOrNull() is IllegalArgumentException &&
                tool.commitToPackedArrays() == original
        }
        if (!rejectedWithoutChange || !customMatches(tool.commitToPackedArrays())) return false
        tool.createFromPackedArrays(skinned)
        val transferred = tool.commitToPackedArrays()
        return transferred[bonesSlot] == skinned[bonesSlot] && transferred[weightsSlot] == skinned[weightsSlot] &&
            customMatches(transferred)
    }
}
