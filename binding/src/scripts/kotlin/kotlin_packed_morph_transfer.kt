package test.project

import godot.api.ArrayMesh
import godot.api.ImporterMesh
import godot.api.Mesh
import godot.api.RenderingServer
import godot.api.VariantType
import godot.scripting.Node
import godot.scripting.PackedArray

class KotlinPackedMorphTransfer : Node() {
    private val vertex = Mesh.ArrayType.VERTEX.value.toInt()
    private val normal = Mesh.ArrayType.NORMAL.value.toInt()
    private val tangent = Mesh.ArrayType.TANGENT.value.toInt()

    private fun packed(rows: List<List<PackedArray?>>): Boolean = rows.size == 2 && rows.all { row ->
        row[vertex]?.variantType == VariantType.PACKED_VECTOR3_ARRAY &&
            row[normal]?.variantType == VariantType.PACKED_VECTOR3_ARRAY &&
            row[tangent]?.variantType == VariantType.PACKED_FLOAT32_ARRAY &&
            row[Mesh.ArrayType.INDEX.value.toInt()] == null
    }

    fun transfer(source: ArrayMesh, target: ArrayMesh): Boolean {
        val importer = ImporterMesh.fromMesh(this, source) ?: return false
        try {
            val shapes = source.surfaceGetPackedBlendShapeArrays(0)
            val serverShapes = RenderingServer.meshSurfaceGetPackedBlendShapeArrays(source.getRid(), 0)
            val importedShapes = listOf(importer.getSurfacePackedBlendShapeArrays(0, 0), importer.getSurfacePackedBlendShapeArrays(0, 1))
            val base = source.surfaceGetPackedArrays(0)
            val flags = source.surfaceGetFormat(0)
            val legacy = source.surfaceGetBlendShapeArrays(0)[0][vertex]
            if (!packed(shapes) || !packed(serverShapes) || !packed(importedShapes) ||
                shapes != serverShapes || shapes != importedShapes || legacy !is List<*> || legacy is PackedArray
            ) return false
            repeat(2) { target.addBlendShape(source.getBlendShapeName(it.toLong())) }
            importer.clear()
            source.clearSurfaces()
            target.addSurfaceFromArrays(Mesh.PrimitiveType.TRIANGLES, base, shapes, flags = flags)
            return target.surfaceGetPackedBlendShapeArrays(0) == shapes
        } finally {
            importer.release()
        }
    }

    fun reject_overwide(source: ArrayMesh): Boolean {
        val importer = ImporterMesh.fromMesh(this, source) ?: return false
        return try {
            val invalid = 1L shl 32
            listOf(
                runCatching { source.surfaceGetPackedBlendShapeArrays(invalid) },
                runCatching { RenderingServer.meshSurfaceGetPackedBlendShapeArrays(source.getRid(), invalid) },
                runCatching { importer.getSurfacePackedBlendShapeArrays(invalid, 0) },
                runCatching { importer.getSurfacePackedBlendShapeArrays(0, invalid) },
            ).all { it.exceptionOrNull() is IllegalArgumentException }
        } finally {
            importer.release()
        }
    }
}
