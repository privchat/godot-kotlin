@file:OptIn(kotlinx.cinterop.ExperimentalForeignApi::class)

package godot.scripting

import godot.api.ShapeCast2D
import godot.api.ShapeCast3D
import godot.api.Thread
import godot.binding.MathKind
import godot.binding.NodeAccess
import godot.binding.Vector2Value
import godot.binding.Vector3Value
import godot.binding.readShapeCastRows

private const val MAX_SHAPE_CAST_CONTACTS = 256L

/** One copied contact from a ShapeCast. Collider identity can outlive the engine object. */
data class ShapeCastContact<V>(
    val point: V, val normal: V, val linearVelocity: V, val collider: PhysicsShapeHit,
)

/** A snapshot of the node's latest sweep. A zero-motion overlap query uses the native 0/0 fractions. */
data class ShapeCastSnapshot<V>(
    val safeFraction: Double, val unsafeFraction: Double, val contacts: List<ShapeCastContact<V>>,
) {
    val isColliding: Boolean get() = contacts.isNotEmpty()
}

/** Copy the cached 2D contacts on the main thread, without rerunning the sweep. */
fun ShapeCast2D.collisionSnapshot(): ShapeCastSnapshot<Vector2>? {
    if (!Thread.isMainThread() || !NodeAccess.isClassOf(instanceId, "ShapeCast2D")) return null
    val count = getCollisionCount()
    if (count !in 0L..MAX_SHAPE_CAST_CONTACTS) return null
    var rows: List<ShapeCastContact<Vector2>>? = null
    NodeAccess.callGenerated(instanceId, "ShapeCast2D", "get_collision_result", 3995934104L, 0, emptyList(),
        consumeRaw = { value ->
            rows = readShapeCastRows(value, count.toInt(), MathKind.VECTOR2) { (it as? Vector2Value)?.value }
        })
    return shapeCastSnapshot(rows, isColliding(), getClosestCollisionSafeFraction(), getClosestCollisionUnsafeFraction())
}

/** Copy the cached 3D contacts on the main thread, without rerunning the sweep. */
fun ShapeCast3D.collisionSnapshot(): ShapeCastSnapshot<Vector3>? {
    if (!Thread.isMainThread() || !NodeAccess.isClassOf(instanceId, "ShapeCast3D")) return null
    val count = getCollisionCount()
    if (count !in 0L..MAX_SHAPE_CAST_CONTACTS) return null
    var rows: List<ShapeCastContact<Vector3>>? = null
    NodeAccess.callGenerated(instanceId, "ShapeCast3D", "get_collision_result", 3995934104L, 0, emptyList(),
        consumeRaw = { value ->
            rows = readShapeCastRows(value, count.toInt(), MathKind.VECTOR3) { (it as? Vector3Value)?.value }
        })
    return shapeCastSnapshot(rows, isColliding(), getClosestCollisionSafeFraction(), getClosestCollisionUnsafeFraction())
}

/**
 * Refresh the node in a main-thread physics phase where its space is accessible, then copy the result.
 * An unavailable node or shape, invalid transform or motion, or out-of-range result capacity is refused
 * before refreshing. A valid miss has an empty contact list. Disabled nodes can be swept explicitly.
 */
fun ShapeCast2D.refreshCollisionSnapshot(owner: GodotScript): ShapeCastSnapshot<Vector2>? {
    if (!Thread.isMainThread() || !NodeAccess.isClassOf(instanceId, "ShapeCast2D") || !isInsideTree ||
        !validCastSettings(getMaxResults(), getMargin()) || !validSweep(getGlobalTransform(), getTargetPosition())
    ) return null
    val shape = getShape(owner) ?: return null
    try {
        if (!shape.getRid().isValid) return null
        forceShapecastUpdate()
        return collisionSnapshot()
    } finally {
        shape.release()
    }
}

/** The 3D equivalent of [ShapeCast2D.refreshCollisionSnapshot]. */
fun ShapeCast3D.refreshCollisionSnapshot(owner: GodotScript): ShapeCastSnapshot<Vector3>? {
    if (!Thread.isMainThread() || !NodeAccess.isClassOf(instanceId, "ShapeCast3D") || !isInsideTree ||
        !validCastSettings(getMaxResults(), getMargin()) || !validSweep(getGlobalTransform(), getTargetPosition())
    ) return null
    val shape = getShape(owner) ?: return null
    try {
        if (!shape.getRid().isValid) return null
        forceShapecastUpdate()
        return collisionSnapshot()
    } finally {
        shape.release()
    }
}

private fun validCastSettings(capacity: Long, margin: Double): Boolean =
    capacity in 1L..MAX_SHAPE_CAST_CONTACTS && margin >= 0.0 && margin.toFloat().isFinite()

private fun validSweep(transform: Transform2D, motion: Vector2): Boolean {
    val (x, y, origin) = transform
    val determinant = x.x.toFloat() * y.y.toFloat() - x.y.toFloat() * y.x.toFloat()
    return determinant.isFinite() && determinant != 0f &&
        validSweepComponent(origin.x, x.x, y.x, 0.0, motion.x, motion.y, 0.0) &&
        validSweepComponent(origin.y, x.y, y.y, 0.0, motion.x, motion.y, 0.0)
}

private fun validSweep(transform: Transform3D, motion: Vector3): Boolean {
    val (x, y, z) = transform.basis
    val (ox, oy, oz) = transform.origin
    val determinant = x.x * (y.y * z.z - y.z * z.y) -
        y.x * (x.y * z.z - x.z * z.y) + z.x * (x.y * y.z - x.z * y.y)
    return determinant.toFloat().isFinite() && determinant.toFloat() != 0f &&
        validSweepComponent(ox, x.x, y.x, z.x, motion.x, motion.y, motion.z) &&
        validSweepComponent(oy, x.y, y.y, z.y, motion.x, motion.y, motion.z) &&
        validSweepComponent(oz, x.z, y.z, z.z, motion.x, motion.y, motion.z)
}

private fun validSweepComponent(origin: Double, x: Double, y: Double, z: Double, dx: Double, dy: Double, dz: Double): Boolean {
    val delta = x.toFloat() * dx.toFloat() + y.toFloat() * dy.toFloat() + z.toFloat() * dz.toFloat()
    return delta.isFinite() && (origin.toFloat() + delta).isFinite()
}

private fun <V> shapeCastSnapshot(
    rows: List<ShapeCastContact<V>>?, colliding: Boolean, safe: Double, unsafe: Double,
): ShapeCastSnapshot<V>? {
    if (rows == null || rows.isNotEmpty() != colliding || safe !in 0.0..1.0 || unsafe !in safe..1.0) return null
    return ShapeCastSnapshot(safe, unsafe, rows)
}
