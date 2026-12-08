package test.project

import godot.api.ArrayMesh
import godot.api.MeshDataTool
import godot.api.VariantType
import godot.scripting.Node
import godot.scripting.PackedArray
import godot.scripting.RefCounted
import godot.scripting.Vector3
import godot.scripting.getOwnedEdgeMeta
import godot.scripting.getOwnedFaceMeta
import godot.scripting.getOwnedVertexMeta

class KotlinMeshdataMetadata : Node() {
    fun edit(tool: MeshDataTool, mesh: ArrayMesh, vertexId: Long, edgeId: Long, faceId: Long): Boolean {
        val vertex = tool.getOwnedVertexMeta(this, 0) as? Map<*, *> ?: return false
        val edge = tool.getOwnedEdgeMeta(this, 0) as? RefCounted ?: return false
        val face = tool.getOwnedFaceMeta(this, 0) as? List<*> ?: return false
        val vertexAsset = vertex["asset"] as? RefCounted ?: return false
        val faceAsset = face[0] as? RefCounted ?: return false
        try {
            val offsets = vertex["offsets"] as? PackedArray
            val indices = face[1] as? PackedArray
            tool.setVertex(0, Vector3(-1.0, 0.0, 0.0))
            val committed = tool.commitToSurface(mesh).value == 0L
            tool.clear()
            return committed && tool.getVertexCount() == 0L && vertexAsset === vertex["repeat"] &&
                vertexAsset.ownsReference && edge.ownsReference && faceAsset.ownsReference &&
                vertexAsset.instanceId == vertexId && edge.instanceId == edgeId && faceAsset.instanceId == faceId &&
                offsets?.variantType == VariantType.PACKED_VECTOR3_ARRAY && offsets == listOf(Vector3(2.0, 3.0, 4.0)) &&
                indices?.variantType == VariantType.PACKED_INT32_ARRAY && indices == listOf(0L, 1L, 2L) && face[2] == null
        } finally {
            vertexAsset.release()
            edge.release()
            faceAsset.release()
        }
    }

    fun reject_invalid(tool: MeshDataTool): Boolean {
        val overwide = 1L shl 32
        val bad = listOf(
            runCatching { tool.getOwnedVertexMeta(this, overwide) },
            runCatching { tool.getOwnedEdgeMeta(this, overwide) },
            runCatching { tool.getOwnedFaceMeta(this, overwide) },
            runCatching { tool.getOwnedVertexMeta(this, -1L) },
            runCatching { tool.getOwnedEdgeMeta(this, tool.getEdgeCount()) },
            runCatching { tool.getOwnedFaceMeta(this, tool.getFaceCount()) },
        ).all { it.exceptionOrNull() is IllegalArgumentException }
        val legacy = runCatching { tool.getEdgeMeta(0) }.exceptionOrNull()
        return bad && legacy is IllegalStateException && legacy.message?.contains("RefCounted") == true
    }
}
