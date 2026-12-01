package godot.scripting

import godot.api.ArrayMesh
import godot.api.GridMap
import godot.api.Mesh
import godot.api.MeshLibrary
import godot.api.Shape3D
import godot.binding.EngineCall
import godot.binding.checkedIntegerSArg

/** A resource with its stock placement transform. Release its reference with [RefCounted.release]. */
data class ResourcePlacement<out T : RefCounted>(val resource: T, val transform: Transform3D)

/** Snapshot the cell mesh placements. Each row takes an independent reference for [owner]. */
fun GridMap.getMeshes(owner: GodotScript): List<ResourcePlacement<Mesh>> =
    EngineCall.ownedTransformRows(owner, "Mesh", false, instanceId, "GridMap", "get_meshes", 3995934104L, 0)
        .map { (id, ticket, transform) ->
            ResourcePlacement(Mesh().apply {
                instanceId = id
                referenceTicket = ticket
            }, transform)
        }

/** Snapshot the baked mesh placements, preserving the engine's bake-on-first-read behavior. */
fun GridMap.getBakeMeshes(owner: GodotScript): List<ResourcePlacement<ArrayMesh>> =
    EngineCall.ownedTransformRows(owner, "ArrayMesh", true, instanceId, "GridMap", "get_bake_meshes", 2915620761L, 0)
        .map { (id, ticket, transform) ->
            ResourcePlacement(ArrayMesh().apply {
                instanceId = id
                referenceTicket = ticket
            }, transform)
        }

/** Snapshot one MeshLibrary item's collision shapes, retaining each independently for [owner]. */
fun MeshLibrary.getItemShapes(owner: GodotScript, id: Long): List<ResourcePlacement<Shape3D>> =
    EngineCall.ownedTransformRows(owner, "Shape3D", true, instanceId, "MeshLibrary", "get_item_shapes", 663333327L, 1,
        checkedIntegerSArg(id, Int.MIN_VALUE.toLong(), Int.MAX_VALUE.toLong(), "MeshLibrary item ID", "int32")).map { (shape, ticket, transform) ->
            ResourcePlacement(Shape3D().apply {
                instanceId = shape
                referenceTicket = ticket
            }, transform)
        }
