package godot.scripting

import godot.api.MeshDataTool
import godot.binding.EngineCall
import godot.binding.OwnedRefs
import godot.binding.SArg

/** Copy runtime vertex metadata, preserving packed kinds and retaining RefCounted values for [owner]. */
fun MeshDataTool.getOwnedVertexMeta(owner: GodotScript, index: Long): Any? {
    OwnedRefs.requireOwner(owner)
    require(index in 0 until getVertexCount()) { "MeshDataTool vertex index is out of range" }
    return EngineCall.ownedVariant(owner, instanceId, "MeshDataTool", "get_vertex_meta", 4227898402L, 1,
        SArg.Number(index), preservePacked = true)
}

/** Copy runtime edge metadata, preserving packed kinds and retaining RefCounted values for [owner]. */
fun MeshDataTool.getOwnedEdgeMeta(owner: GodotScript, index: Long): Any? {
    OwnedRefs.requireOwner(owner)
    require(index in 0 until getEdgeCount()) { "MeshDataTool edge index is out of range" }
    return EngineCall.ownedVariant(owner, instanceId, "MeshDataTool", "get_edge_meta", 4227898402L, 1,
        SArg.Number(index), preservePacked = true)
}

/** Copy runtime face metadata, preserving packed kinds and retaining RefCounted values for [owner]. */
fun MeshDataTool.getOwnedFaceMeta(owner: GodotScript, index: Long): Any? {
    OwnedRefs.requireOwner(owner)
    require(index in 0 until getFaceCount()) { "MeshDataTool face index is out of range" }
    return EngineCall.ownedVariant(owner, instanceId, "MeshDataTool", "get_face_meta", 4227898402L, 1,
        SArg.Number(index), preservePacked = true)
}
