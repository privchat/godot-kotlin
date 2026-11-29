package godot.scripting

import godot.api.NavigationPathQueryParameters2D
import godot.api.NavigationPathQueryParameters3D
import godot.api.NavigationPathQueryResult2D
import godot.api.NavigationPathQueryResult3D
import godot.api.NavigationServer2D
import godot.api.NavigationServer3D
import godot.api.Thread
import godot.binding.NodeAccess

enum class NavigationPathSegmentType { REGION, LINK }

/** A detached path. An optional metadata column is null when its query flag was unset. */
data class NavigationPathSnapshot<V>(
    val points: List<V>,
    val length: Double,
    val segmentTypes: List<NavigationPathSegmentType>?,
    val segmentRids: List<RID>?,
    val ownerIds: List<Long>?,
)

/**
 * Query a synchronized 2D map on the main thread and copy the caller's reusable result.
 * A valid query without a path yields an empty [NavigationPathSnapshot.points].
 * An unavailable map or invalid input returns null before updating the result.
 */
fun NavigationServer2D.queryPathSnapshot(
    parameters: NavigationPathQueryParameters2D,
    result: NavigationPathQueryResult2D,
): NavigationPathSnapshot<Vector2>? {
    if (!Thread.isMainThread() || !NodeAccess.isClassOf(instanceId, "NavigationServer2D") ||
        !NodeAccess.isClassOf(parameters.instanceId, "NavigationPathQueryParameters2D") ||
        !NodeAccess.isClassOf(result.instanceId, "NavigationPathQueryResult2D")) return null
    val map = parameters.map
    val flags = parameters.metadataFlags.value
    if (!parameters.startPosition.finite() || !parameters.targetPosition.finite() ||
        !validPathOptions(flags, parameters.pathfindingAlgorithm.value, parameters.pathPostprocessing.value,
            parameters.simplifyEpsilon, parameters.pathReturnMaxLength, parameters.pathReturnMaxRadius,
            parameters.pathSearchMaxDistance) ||
        !map.isValid || map !in getMaps() || mapGetIterationId(map) == 0L) return null
    queryPath(parameters, result)
    val points = result.path
    if (points.any { !it.finite() }) return null
    return copiedPath(points, result.pathLength, flags, result.pathTypes, result.pathRids, result.pathOwnerIds)
}

/** The equivalent synchronous 3D query. The returned RIDs carry identity without taking ownership. */
fun NavigationServer3D.queryPathSnapshot(
    parameters: NavigationPathQueryParameters3D,
    result: NavigationPathQueryResult3D,
): NavigationPathSnapshot<Vector3>? {
    if (!Thread.isMainThread() || !NodeAccess.isClassOf(instanceId, "NavigationServer3D") ||
        !NodeAccess.isClassOf(parameters.instanceId, "NavigationPathQueryParameters3D") ||
        !NodeAccess.isClassOf(result.instanceId, "NavigationPathQueryResult3D")) return null
    val map = parameters.map
    val flags = parameters.metadataFlags.value
    if (!parameters.startPosition.finite() || !parameters.targetPosition.finite() ||
        !validPathOptions(flags, parameters.pathfindingAlgorithm.value, parameters.pathPostprocessing.value,
            parameters.simplifyEpsilon, parameters.pathReturnMaxLength, parameters.pathReturnMaxRadius,
            parameters.pathSearchMaxDistance) ||
        !map.isValid || map !in getMaps() || mapGetIterationId(map) == 0L) return null
    queryPath(parameters, result)
    val points = result.path
    if (points.any { !it.finite() }) return null
    return copiedPath(points, result.pathLength, flags, result.pathTypes, result.pathRids, result.pathOwnerIds)
}

private fun Vector2.finite(): Boolean = x.toFloat().isFinite() && y.toFloat().isFinite()
private fun Vector3.finite(): Boolean = x.toFloat().isFinite() && y.toFloat().isFinite() && z.toFloat().isFinite()

private const val TYPES_FLAG = 1L
private const val RIDS_FLAG = 2L
private const val OWNERS_FLAG = 4L

private fun validPathOptions(flags: Long, algorithm: Long, postprocessing: Long, vararg distances: Double): Boolean =
    flags and (TYPES_FLAG or RIDS_FLAG or OWNERS_FLAG).inv() == 0L && algorithm == 0L &&
        postprocessing in 0L..2L && distances.all { it >= 0.0 && it.toFloat().isFinite() }

private fun <V> copiedPath(
    points: List<V>,
    length: Double,
    flags: Long,
    types: List<Long>,
    rids: List<RID>,
    owners: List<Long>,
): NavigationPathSnapshot<V>? {
    if (!length.isFinite() || length < 0 || (points.isEmpty() && length != 0.0)) return null
    if (types.size != expectedColumnSize(points.size, flags, TYPES_FLAG) ||
        rids.size != expectedColumnSize(points.size, flags, RIDS_FLAG) ||
        owners.size != expectedColumnSize(points.size, flags, OWNERS_FLAG)) return null
    val segmentTypes = types.map { type ->
        when (type) {
            0L -> NavigationPathSegmentType.REGION
            1L -> NavigationPathSegmentType.LINK
            else -> return null
        }
    }
    return NavigationPathSnapshot(
        points.toList(), length, segmentTypes.takeIf { flags and TYPES_FLAG != 0L },
        rids.toList().takeIf { flags and RIDS_FLAG != 0L }, owners.toList().takeIf { flags and OWNERS_FLAG != 0L },
    )
}

private fun expectedColumnSize(pointCount: Int, flags: Long, flag: Long): Int =
    if (flags and flag != 0L) pointCount else 0
