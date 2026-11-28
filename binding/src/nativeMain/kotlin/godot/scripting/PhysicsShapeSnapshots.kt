package godot.scripting

import godot.api.PhysicsDirectSpaceState2D
import godot.api.PhysicsDirectSpaceState3D
import godot.api.PhysicsIntersectShapeResult2D
import godot.api.PhysicsIntersectShapeResult3D
import godot.api.PhysicsShapeQueryParameters2D
import godot.api.PhysicsShapeQueryParameters3D
import godot.api.Thread

/** Copied identity for a collider shape. No reference to the collider or physics result is retained. */
data class PhysicsShapeHit(val colliderId: Long, val colliderRid: RID, val shapeIndex: Long) {
    /** A collider can disappear after the query. Resolve the identity again before using it. */
    fun isColliderAlive(): Boolean = colliderId != 0L && Godot.isAlive(colliderId)
}

/**
 * Query while the 2D physics space is accessible on the main thread, such as in
 * _physics_process. Uses the caller's result buffer and returns copied hit identities.
 * A valid miss returns an empty list. Unavailable objects or a missing query shape return null.
 */
fun PhysicsDirectSpaceState2D.intersectShapeSnapshot(
    parameters: PhysicsShapeQueryParameters2D, result: PhysicsIntersectShapeResult2D,
): List<PhysicsShapeHit>? {
    if (!Thread.isMainThread() || !Godot.isAlive(instanceId) || !Godot.isAlive(parameters.instanceId) ||
        !Godot.isAlive(result.instanceId) || !parameters.shapeRid.isValid
    ) return null
    val capacity = result.maxIntersections
    if (capacity <= 0) return null
    if (!intersectShapeInto(parameters, result)) return emptyList()
    return copyShapeHits(result.getIntersectionCount(), capacity,
        result::getColliderId, result::getColliderRid, result::getColliderShape)
}

/** The 3D equivalent of the main-thread 2D shape snapshot. */
fun PhysicsDirectSpaceState3D.intersectShapeSnapshot(
    parameters: PhysicsShapeQueryParameters3D, result: PhysicsIntersectShapeResult3D,
): List<PhysicsShapeHit>? {
    if (!Thread.isMainThread() || !Godot.isAlive(instanceId) || !Godot.isAlive(parameters.instanceId) ||
        !Godot.isAlive(result.instanceId) || !parameters.shapeRid.isValid
    ) return null
    val capacity = result.maxIntersections
    if (capacity <= 0) return null
    if (!intersectShapeInto(parameters, result)) return emptyList()
    return copyShapeHits(result.getIntersectionCount(), capacity,
        result::getColliderId, result::getColliderRid, result::getColliderShape)
}

internal fun copyShapeHits(
    count: Long, capacity: Long, colliderId: (Long) -> Long, rid: (Long) -> RID, shape: (Long) -> Long,
): List<PhysicsShapeHit>? {
    if (count !in 0L..capacity || count > Int.MAX_VALUE) return null
    return List(count.toInt()) { index ->
        val slot = index.toLong()
        PhysicsShapeHit(colliderId(slot), rid(slot), shape(slot))
    }
}
