package test.project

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
import godot.api.Resource
import godot.scripting.PackedArray
import godot.scripting.PackedFloat64Array
import godot.scripting.PackedInt64Array
import godot.scripting.PhysicsContactPair
import godot.scripting.PhysicsRestContact
import godot.scripting.PhysicsShapeHit
import godot.scripting.Vector2
import godot.scripting.Vector3
import godot.scripting.collideShapeSnapshot
import godot.scripting.getRestInfoSnapshot
import godot.scripting.intersectPointSnapshot

class KotlinPhysicsContactSnapshots : Resource() {
    private var firstPoint2D = emptyList<PhysicsShapeHit>()
    private var firstPairs2D = emptyList<PhysicsContactPair<Vector2>>()
    private var firstRest2D: PhysicsRestContact<Vector2>? = null

    fun point_2d(space: PhysicsDirectSpaceState2D, parameters: PhysicsPointQueryParameters2D,
        result: PhysicsIntersectPointResult2D, remember: Boolean): Any? {
        val hits = space.intersectPointSnapshot(parameters, result) ?: return null
        if (remember) firstPoint2D = hits
        return PackedArray.int64(hitValues(hits))
    }

    fun pairs_2d(space: PhysicsDirectSpaceState2D, parameters: PhysicsShapeQueryParameters2D,
        result: PhysicsCollideShapeResult2D, remember: Boolean): Any? {
        val pairs = space.collideShapeSnapshot(parameters, result) ?: return null
        if (remember) firstPairs2D = pairs
        return PackedArray.float64(pairs2DValues(pairs))
    }

    fun rest_2d(space: PhysicsDirectSpaceState2D, parameters: PhysicsShapeQueryParameters2D,
        result: PhysicsGetRestInfoResult2D, remember: Boolean): Any? {
        val rest = space.getRestInfoSnapshot(parameters, result) ?: return null
        if (remember) firstRest2D = rest
        return PackedArray.int64(hitValues(listOf(rest.collider)))
    }

    fun old_point_2d(): PackedInt64Array = PackedInt64Array(hitValues(firstPoint2D))
    fun old_pairs_2d(): PackedFloat64Array = PackedFloat64Array(pairs2DValues(firstPairs2D))
    fun old_rest_2d(): PackedInt64Array = PackedInt64Array(hitValues(listOfNotNull(firstRest2D?.collider)))
    fun old_geometry_2d(): PackedFloat64Array = PackedFloat64Array(firstRest2D?.let {
        coordinateValues(it.point) + coordinateValues(it.normal) + coordinateValues(it.colliderVelocity)
    } ?: emptyList())

    private fun pairs2DValues(pairs: List<PhysicsContactPair<Vector2>>): List<Double> =
        pairs.flatMap { coordinateValues(it.pointOnQueriedShape) + coordinateValues(it.pointOnCollidingShape) }

    private fun coordinateValues(value: Vector2): List<Double> = listOf(value.x, value.y)

    private var firstPoint3D = emptyList<PhysicsShapeHit>()
    private var firstPairs3D = emptyList<PhysicsContactPair<Vector3>>()
    private var firstRest3D: PhysicsRestContact<Vector3>? = null

    fun point_3d(space: PhysicsDirectSpaceState3D, parameters: PhysicsPointQueryParameters3D,
        result: PhysicsIntersectPointResult3D, remember: Boolean): Any? {
        val hits = space.intersectPointSnapshot(parameters, result) ?: return null
        if (remember) firstPoint3D = hits
        return PackedArray.int64(hitValues(hits))
    }

    fun pairs_3d(space: PhysicsDirectSpaceState3D, parameters: PhysicsShapeQueryParameters3D,
        result: PhysicsCollideShapeResult3D, remember: Boolean): Any? {
        val pairs = space.collideShapeSnapshot(parameters, result) ?: return null
        if (remember) firstPairs3D = pairs
        return PackedArray.float64(pairs3DValues(pairs))
    }

    fun rest_3d(space: PhysicsDirectSpaceState3D, parameters: PhysicsShapeQueryParameters3D,
        result: PhysicsGetRestInfoResult3D, remember: Boolean): Any? {
        val rest = space.getRestInfoSnapshot(parameters, result) ?: return null
        if (remember) firstRest3D = rest
        return PackedArray.int64(hitValues(listOf(rest.collider)))
    }

    fun old_point_3d(): PackedInt64Array = PackedInt64Array(hitValues(firstPoint3D))
    fun old_pairs_3d(): PackedFloat64Array = PackedFloat64Array(pairs3DValues(firstPairs3D))
    fun old_rest_3d(): PackedInt64Array = PackedInt64Array(hitValues(listOfNotNull(firstRest3D?.collider)))
    fun old_geometry_3d(): PackedFloat64Array = PackedFloat64Array(firstRest3D?.let {
        coordinateValues(it.point) + coordinateValues(it.normal) + coordinateValues(it.colliderVelocity)
    } ?: emptyList())

    private fun pairs3DValues(pairs: List<PhysicsContactPair<Vector3>>): List<Double> =
        pairs.flatMap { coordinateValues(it.pointOnQueriedShape) + coordinateValues(it.pointOnCollidingShape) }

    private fun coordinateValues(value: Vector3): List<Double> = listOf(value.x, value.y, value.z)

    fun live_count(): Long = (firstPoint2D + firstPoint3D + listOfNotNull(firstRest2D?.collider, firstRest3D?.collider))
        .count { it.isColliderAlive() }.toLong()

    private fun hitValues(hits: List<PhysicsShapeHit>): List<Long> =
        hits.sortedBy { it.colliderId }.flatMap { listOf(it.colliderId, it.colliderRid.id, it.shapeIndex) }
}
