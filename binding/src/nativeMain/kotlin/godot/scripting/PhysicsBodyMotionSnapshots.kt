package godot.scripting

import godot.api.PhysicsBody2D
import godot.api.PhysicsBody3D
import godot.api.PhysicsServer2D
import godot.api.PhysicsServer3D
import godot.api.PhysicsTestMotionParameters2D
import godot.api.PhysicsTestMotionParameters3D
import godot.api.PhysicsTestMotionResult2D
import godot.api.PhysicsTestMotionResult3D
import godot.api.Thread

/** A contact reported by a body motion test, detached from the engine's result resource. */
data class PhysicsBodyMotionContact<V>(
    val point: V,
    val normal: V,
    val depth: Double,
    val localShapeIndex: Long,
    val colliderVelocity: V,
    val collider: PhysicsShapeHit,
)

/**
 * The engine's copied travel and remaining motion. Collision fractions are present
 * only when the engine returns a collision; a miss can leave those fields stale.
 */
data class PhysicsBodyMotionSnapshot<V>(
    val travel: V,
    val remainder: V,
    val safeFraction: Double?,
    val unsafeFraction: Double?,
    val contacts: List<PhysicsBodyMotionContact<V>>,
)

/**
 * Test an attached 2D body without moving it. Use the main thread while the physics
 * space is accessible. Invalid inputs return null before updating the caller's buffer.
 */
fun PhysicsBody2D.testMotionSnapshot(
    parameters: PhysicsTestMotionParameters2D, result: PhysicsTestMotionResult2D,
): PhysicsBodyMotionSnapshot<Vector2>? {
    if (!bodyMotionReady(instanceId, parameters.instanceId, result.instanceId) || !isInsideTree ||
        !parameters.margin.isFinite() || !parameters.motion.isFiniteBodyMotion()
    ) return null
    val pose = parameters.from
    if (!pose.x.isFiniteBodyMotion() || !pose.y.isFiniteBodyMotion() || !pose.origin.isFiniteBodyMotion()) return null
    val body = getRid()
    if (!body.isValid || !PhysicsServer2D.bodyGetSpace(body).isValid) return null
    if (!PhysicsServer2D.bodyTestMotion(body, parameters, result))
        return PhysicsBodyMotionSnapshot(result.getTravel(), result.getRemainder(), null, null, emptyList())
    val contact = PhysicsBodyMotionContact(
        result.getCollisionPoint(), result.getCollisionNormal(), result.getCollisionDepth(), result.getCollisionLocalShape(),
        result.getColliderVelocity(), PhysicsShapeHit(result.getColliderId(), result.getColliderRid(), result.getColliderShape()),
    )
    return PhysicsBodyMotionSnapshot(result.getTravel(), result.getRemainder(), result.getCollisionSafeFraction(),
        result.getCollisionUnsafeFraction(), listOf(contact))
}

/** The main-thread 3D body test can return multiple contacts, each with its own copied identity. */
fun PhysicsBody3D.testMotionSnapshot(
    parameters: PhysicsTestMotionParameters3D, result: PhysicsTestMotionResult3D,
): PhysicsBodyMotionSnapshot<Vector3>? {
    if (!bodyMotionReady(instanceId, parameters.instanceId, result.instanceId) || !isInsideTree ||
        !parameters.margin.isFinite() || !parameters.motion.isFiniteBodyMotion()
    ) return null
    val capacity = parameters.maxCollisions
    // MotionResult holds 32 contacts in the pinned engine.
    if (capacity !in 1L..32L) return null
    val pose = parameters.from
    if (!pose.basis.x.isFiniteBodyMotion() || !pose.basis.y.isFiniteBodyMotion() ||
        !pose.basis.z.isFiniteBodyMotion() || !pose.origin.isFiniteBodyMotion()
    ) return null
    val body = getRid()
    if (!body.isValid || !PhysicsServer3D.bodyGetSpace(body).isValid) return null
    if (!PhysicsServer3D.bodyTestMotion(body, parameters, result))
        return PhysicsBodyMotionSnapshot(result.getTravel(), result.getRemainder(), null, null, emptyList())
    val count = result.getCollisionCount()
    if (count !in 1L..capacity) return null
    val contacts = List(count.toInt()) { index ->
        val slot = index.toLong()
        PhysicsBodyMotionContact(
            result.getCollisionPoint(slot), result.getCollisionNormal(slot), result.getCollisionDepth(slot),
            result.getCollisionLocalShape(slot), result.getColliderVelocity(slot),
            PhysicsShapeHit(result.getColliderId(slot), result.getColliderRid(slot), result.getColliderShape(slot)),
        )
    }
    return PhysicsBodyMotionSnapshot(result.getTravel(), result.getRemainder(), result.getCollisionSafeFraction(),
        result.getCollisionUnsafeFraction(), contacts)
}

private fun bodyMotionReady(bodyId: Long, parametersId: Long, resultId: Long): Boolean =
    Thread.isMainThread() && Godot.isAlive(bodyId) && Godot.isAlive(parametersId) && Godot.isAlive(resultId)

private fun Vector2.isFiniteBodyMotion() = x.isFinite() && y.isFinite()

private fun Vector3.isFiniteBodyMotion() = x.isFinite() && y.isFinite() && z.isFinite()
