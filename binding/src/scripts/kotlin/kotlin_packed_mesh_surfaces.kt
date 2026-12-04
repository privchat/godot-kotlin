package test.project

import godot.api.ArrayMesh
import godot.api.ImporterMesh
import godot.api.Mesh
import godot.api.SurfaceTool
import godot.api.VariantType
import godot.scripting.Node
import godot.scripting.PackedArray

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
        return listOf(wrongType, wrongLength, overwideIndex).all {
            runCatching { tool.createFromPackedArrays(it) }.exceptionOrNull() is IllegalArgumentException
        } && customMatches(tool.commitToPackedArrays()) && tool.commitToPackedArrays() == original
    }
}
