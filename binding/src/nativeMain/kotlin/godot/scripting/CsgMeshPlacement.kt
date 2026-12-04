package godot.scripting

import godot.api.ArrayMesh
import godot.api.CSGShape3D
import godot.api.Thread
import godot.binding.EngineCall

/**
 * Read the latest mesh placement already baked by Godot, or an empty list when none is available.
 * Call on the main thread. Each row owns an independent ArrayMesh reference for [owner].
 */
fun CSGShape3D.getMeshes(owner: GodotScript): List<ResourcePlacement<ArrayMesh>> {
    check(Thread.isMainThread()) { "CSG mesh placements must be read on the main thread" }
    return EngineCall.ownedTransformRows(owner, "ArrayMesh", false, instanceId,
        "CSGShape3D", "get_meshes", 3995934104L, 0).map { (id, ticket, transform) ->
        val mesh = ArrayMesh().apply {
            instanceId = id
            referenceTicket = ticket
        }
        ResourcePlacement(mesh, transform)
    }
}
