package godot.scripting

import godot.api.PhysicsCollideShapeResult2D
import godot.api.PhysicsCollideShapeResult3D
import godot.api.PhysicsDirectSpaceState2D
import godot.api.PhysicsDirectSpaceState3D
import godot.api.PhysicsGetRestInfoResult2D
import godot.api.PhysicsGetRestInfoResult3D
import godot.api.PhysicsIntersectPointResult2D
import godot.api.PhysicsIntersectPointResult3D
import godot.api.PhysicsPointQueryParameters2D
import godot.api.PhysicsPointQueryParameters3D
import godot.api.PhysicsShapeQueryParameters2D
import godot.api.PhysicsShapeQueryParameters3D
import godot.api.Thread

/** A detached pair of corresponding surface points from a shape overlap. */
data class PhysicsContactPair<V>(val pointOnQueriedShape: V, val pointOnCollidingShape: V)

/** The closest resting contact copied from a shape query. */
data class PhysicsRestContact<V>(
    val point: V, val normal: V, val colliderVelocity: V, val collider: PhysicsShapeHit,
)

/**
 * Query on the main thread while the 2D physics space is accessible.
 * A miss yields an empty list. Invalid inputs return null before updating the result.
 */
fun PhysicsDirectSpaceState2D.intersectPointSnapshot(
    parameters: PhysicsPointQueryParameters2D, result: PhysicsIntersectPointResult2D,
): List<PhysicsShapeHit>? {
    if (!queryReady(instanceId, parameters.instanceId, result.instanceId) || !parameters.position.isFiniteContactVector())
        return null
    val capacity = result.maxIntersections
    if (capacity <= 0) return null
    if (!intersectPointInto(parameters, result)) return emptyList()
    return copyShapeHits(result.getIntersectionCount(), capacity,
        result::getColliderId, result::getColliderRid, result::getColliderShape)
}

/** The 3D equivalent of the main-thread 2D point snapshot. */
fun PhysicsDirectSpaceState3D.intersectPointSnapshot(
    parameters: PhysicsPointQueryParameters3D, result: PhysicsIntersectPointResult3D,
): List<PhysicsShapeHit>? {
    if (!queryReady(instanceId, parameters.instanceId, result.instanceId) || !parameters.position.isFiniteContactVector())
        return null
    val capacity = result.maxIntersections
    if (capacity <= 0) return null
    if (!intersectPointInto(parameters, result)) return emptyList()
    return copyShapeHits(result.getIntersectionCount(), capacity,
        result::getColliderId, result::getColliderRid, result::getColliderShape)
}

/**
 * Copy the collision pairs from a reusable 2D buffer while the main-thread space is accessible.
 * A miss yields an empty list. Invalid inputs return null before updating the result.
 */
fun PhysicsDirectSpaceState2D.collideShapeSnapshot(
    parameters: PhysicsShapeQueryParameters2D, result: PhysicsCollideShapeResult2D,
): List<PhysicsContactPair<Vector2>>? {
    if (!queryReady(instanceId, parameters.instanceId, result.instanceId) || !parameters.validContactShape()) return null
    val capacity = result.maxCollisions
    if (capacity <= 0) return null
    if (!collideShapeInto(parameters, result)) return emptyList()
    return copyContactPairs(result.getCollisionCount(), capacity,
        result::getPointOnQueriedShape, result::getPointOnCollidingShape)
}

/** The 3D equivalent of the main-thread 2D contact-pair snapshot. */
fun PhysicsDirectSpaceState3D.collideShapeSnapshot(
    parameters: PhysicsShapeQueryParameters3D, result: PhysicsCollideShapeResult3D,
): List<PhysicsContactPair<Vector3>>? {
    if (!queryReady(instanceId, parameters.instanceId, result.instanceId) || !parameters.validContactShape()) return null
    val capacity = result.maxCollisions
    if (capacity <= 0) return null
    if (!collideShapeInto(parameters, result)) return emptyList()
    return copyContactPairs(result.getCollisionCount(), capacity,
        result::getPointOnQueriedShape, result::getPointOnCollidingShape)
}

/**
 * Copy the closest resting contact while the main-thread 2D space is accessible.
 * A miss or invalid input returns null. A failed call never copies a stale result.
 */
fun PhysicsDirectSpaceState2D.getRestInfoSnapshot(
    parameters: PhysicsShapeQueryParameters2D, result: PhysicsGetRestInfoResult2D,
): PhysicsRestContact<Vector2>? {
    if (!queryReady(instanceId, parameters.instanceId, result.instanceId) || !parameters.validContactShape() ||
        !getRestInfoInto(parameters, result)) return null
    return PhysicsRestContact(result.point, result.normal, result.colliderVelocity,
        PhysicsShapeHit(result.colliderId, result.colliderRid, result.colliderShape))
}

/** The 3D equivalent of the main-thread 2D resting-contact snapshot. */
fun PhysicsDirectSpaceState3D.getRestInfoSnapshot(
    parameters: PhysicsShapeQueryParameters3D, result: PhysicsGetRestInfoResult3D,
): PhysicsRestContact<Vector3>? {
    if (!queryReady(instanceId, parameters.instanceId, result.instanceId) || !parameters.validContactShape() ||
        !getRestInfoInto(parameters, result)) return null
    return PhysicsRestContact(result.point, result.normal, result.colliderVelocity,
        PhysicsShapeHit(result.colliderId, result.colliderRid, result.colliderShape))
}

private fun queryReady(spaceId: Long, parametersId: Long, resultId: Long): Boolean =
    Thread.isMainThread() && Godot.isAlive(spaceId) && Godot.isAlive(parametersId) && Godot.isAlive(resultId)

private fun <V> copyContactPairs(
    count: Long, capacity: Long, queryPoint: (Long) -> V, colliderPoint: (Long) -> V,
): List<PhysicsContactPair<V>>? {
    if (count !in 0L..capacity || count > Int.MAX_VALUE) return null
    return List(count.toInt()) { index ->
        val slot = index.toLong()
        PhysicsContactPair(queryPoint(slot), colliderPoint(slot))
    }
}

private fun PhysicsShapeQueryParameters2D.validContactShape(): Boolean {
    if (!shapeRid.isValid || !margin.isFinite() || !motion.isFiniteContactVector()) return false
    val pose = transform
    return pose.x.isFiniteContactVector() && pose.y.isFiniteContactVector() && pose.origin.isFiniteContactVector()
}

private fun PhysicsShapeQueryParameters3D.validContactShape(): Boolean {
    if (!shapeRid.isValid || !margin.isFinite() || !motion.isFiniteContactVector()) return false
    val pose = transform
    return pose.basis.x.isFiniteContactVector() && pose.basis.y.isFiniteContactVector() &&
        pose.basis.z.isFiniteContactVector() && pose.origin.isFiniteContactVector()
}

private fun Vector2.isFiniteContactVector() = x.isFinite() && y.isFinite()

private fun Vector3.isFiniteContactVector() = x.isFinite() && y.isFinite() && z.isFinite()
