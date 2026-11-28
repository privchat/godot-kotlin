package godot.scripting

import godot.api.PhysicsDirectSpaceState2D
import godot.api.PhysicsDirectSpaceState3D
import godot.api.PhysicsIntersectRayResult2D
import godot.api.PhysicsIntersectRayResult3D
import godot.api.PhysicsRayQueryParameters2D
import godot.api.PhysicsRayQueryParameters3D
import godot.api.Thread

/** The position, normal and collider identity copied from a 2D ray hit. */
data class PhysicsRayHit2D(val position: Vector2, val normal: Vector2, val collider: PhysicsShapeHit)

/** The position, normal and collider identity copied from a 3D ray hit. Godot uses -1 for an unavailable face index. */
data class PhysicsRayHit3D(
    val position: Vector3, val normal: Vector3, val collider: PhysicsShapeHit, val faceIndex: Long,
)

/**
 * Query on the main thread while the 2D physics space is accessible, such as in _physics_process.
 * Reuses the caller's result buffer. A miss, unavailable object or invalid ray returns null.
 * The returned hit retains no reference to the buffer or collider.
 */
fun PhysicsDirectSpaceState2D.intersectRaySnapshot(
    parameters: PhysicsRayQueryParameters2D, result: PhysicsIntersectRayResult2D,
): PhysicsRayHit2D? {
    if (!Thread.isMainThread() || !Godot.isAlive(instanceId) || !Godot.isAlive(parameters.instanceId) ||
        !Godot.isAlive(result.instanceId)
    ) return null
    val from = parameters.from
    val to = parameters.to
    if (!from.isFiniteRayEndpoint() || !to.isFiniteRayEndpoint() || (from.x == to.x && from.y == to.y)) return null
    if (!intersectRayInto(parameters, result)) return null
    return PhysicsRayHit2D(result.getPosition(), result.getNormal(),
        PhysicsShapeHit(result.getColliderId(), result.getColliderRid(), result.getColliderShape()))
}

/** The 3D equivalent of the main-thread 2D ray snapshot. */
fun PhysicsDirectSpaceState3D.intersectRaySnapshot(
    parameters: PhysicsRayQueryParameters3D, result: PhysicsIntersectRayResult3D,
): PhysicsRayHit3D? {
    if (!Thread.isMainThread() || !Godot.isAlive(instanceId) || !Godot.isAlive(parameters.instanceId) ||
        !Godot.isAlive(result.instanceId)
    ) return null
    val from = parameters.from
    val to = parameters.to
    if (!from.isFiniteRayEndpoint() || !to.isFiniteRayEndpoint() || (from.x == to.x && from.y == to.y && from.z == to.z)) return null
    if (!intersectRayInto(parameters, result)) return null
    return PhysicsRayHit3D(result.getPosition(), result.getNormal(),
        PhysicsShapeHit(result.getColliderId(), result.getColliderRid(), result.getColliderShape()),
        result.getColliderFaceIndex())
}

private fun Vector2.isFiniteRayEndpoint() = x.isFinite() && y.isFinite()

private fun Vector3.isFiniteRayEndpoint() = x.isFinite() && y.isFinite() && z.isFinite()
