package godot.scripting

import godot.api.PhysicsCastMotionResult2D
import godot.api.PhysicsCastMotionResult3D
import godot.api.PhysicsDirectSpaceState2D
import godot.api.PhysicsDirectSpaceState3D
import godot.api.PhysicsShapeQueryParameters2D
import godot.api.PhysicsShapeQueryParameters3D
import godot.api.Thread

/** Copied bounds on how far a shape can move along its requested motion before contact. */
data class PhysicsMotionSnapshot(val safeFraction: Double, val unsafeFraction: Double) {
    val blocked: Boolean get() = safeFraction < 1.0
}

/**
 * Reuse a caller-owned result while the 2D space is accessible on the main thread,
 * such as in _physics_process. Clear motion yields two fractions of 1.0.
 * Unavailable objects, missing shapes or invalid motion return null.
 */
fun PhysicsDirectSpaceState2D.castMotionSnapshot(
    parameters: PhysicsShapeQueryParameters2D, result: PhysicsCastMotionResult2D,
): PhysicsMotionSnapshot? {
    if (!Thread.isMainThread() || !Godot.isAlive(instanceId) || !Godot.isAlive(parameters.instanceId) ||
        !Godot.isAlive(result.instanceId) || !parameters.shapeRid.isValid
    ) return null
    val motion = parameters.motion
    if (!motion.x.isFinite() || !motion.y.isFinite()) return null
    val hit = castMotionInto(parameters, result)
    return motionSnapshot(hit, result.getSafeFraction(), result.getUnsafeFraction())
}

/** The 3D equivalent of the main-thread 2D motion snapshot. */
fun PhysicsDirectSpaceState3D.castMotionSnapshot(
    parameters: PhysicsShapeQueryParameters3D, result: PhysicsCastMotionResult3D,
): PhysicsMotionSnapshot? {
    if (!Thread.isMainThread() || !Godot.isAlive(instanceId) || !Godot.isAlive(parameters.instanceId) ||
        !Godot.isAlive(result.instanceId) || !parameters.shapeRid.isValid
    ) return null
    val motion = parameters.motion
    if (!motion.x.isFinite() || !motion.y.isFinite() || !motion.z.isFinite()) return null
    val hit = castMotionInto(parameters, result)
    return motionSnapshot(hit, result.getSafeFraction(), result.getUnsafeFraction())
}

private fun motionSnapshot(hit: Boolean, safe: Double, unsafe: Double): PhysicsMotionSnapshot? {
    if (safe !in 0.0..1.0 || unsafe !in safe..1.0 || hit != (safe < 1.0)) return null
    return PhysicsMotionSnapshot(safe, unsafe)
}
