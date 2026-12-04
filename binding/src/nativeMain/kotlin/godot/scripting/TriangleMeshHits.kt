package godot.scripting

import godot.api.TriangleMesh

/** The native face number, surface position and normal copied from a TriangleMesh BVH hit. */
data class TriangleMeshHit(val position: Vector3, val normal: Vector3, val faceIndex: Int)

/** Query the mesh without borrowing its BVH or any engine object. Misses and invalid inputs return null. */
fun TriangleMesh.intersectRaySnapshot(begin: Vector3, direction: Vector3): TriangleMeshHit? {
    if (!begin.fitsSinglePrecision() || !direction.fitsSinglePrecision() ||
        direction.sameSinglePrecision(Vector3(0.0, 0.0, 0.0)) || !Godot.isAlive(instanceId)) return null
    return intersectRay(begin, direction).triangleHit()
}

/** The bounded-segment equivalent of [intersectRaySnapshot]. */
fun TriangleMesh.intersectSegmentSnapshot(begin: Vector3, end: Vector3): TriangleMeshHit? {
    if (!begin.fitsSinglePrecision() || !end.fitsSinglePrecision() ||
        begin.sameSinglePrecision(end) || !Godot.isAlive(instanceId)) return null
    return intersectSegment(begin, end).triangleHit()
}

private fun Map<Any?, Any?>.triangleHit(): TriangleMeshHit? {
    val position = get("position") as? Vector3 ?: return null
    val normal = get("normal") as? Vector3 ?: return null
    val faceIndex = get("face_index") as? Long ?: return null
    if (!position.fitsSinglePrecision() || !normal.fitsSinglePrecision() || faceIndex !in 0L..Int.MAX_VALUE.toLong())
        return null
    return TriangleMeshHit(position, normal, faceIndex.toInt())
}

private fun Vector3.fitsSinglePrecision() =
    x.toFloat().isFinite() && y.toFloat().isFinite() && z.toFloat().isFinite()

private fun Vector3.sameSinglePrecision(other: Vector3) =
    x.toFloat() == other.x.toFloat() && y.toFloat() == other.y.toFloat() && z.toFloat() == other.z.toFloat()
