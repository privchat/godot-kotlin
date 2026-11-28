package test.project

import godot.api.PhysicsDirectSpaceState2D
import godot.api.PhysicsDirectSpaceState3D
import godot.api.PhysicsIntersectShapeResult2D
import godot.api.PhysicsIntersectShapeResult3D
import godot.api.PhysicsShapeQueryParameters2D
import godot.api.PhysicsShapeQueryParameters3D
import godot.api.Resource
import godot.scripting.PackedArray
import godot.scripting.PackedInt64Array
import godot.scripting.PhysicsShapeHit
import godot.scripting.intersectShapeSnapshot

class KotlinPhysicsShapeSnapshots : Resource() {
    private var first2D = emptyList<PhysicsShapeHit>()
    private var first3D = emptyList<PhysicsShapeHit>()

    fun shape_2d(
        space: PhysicsDirectSpaceState2D, parameters: PhysicsShapeQueryParameters2D,
        result: PhysicsIntersectShapeResult2D, remember: Boolean,
    ): Any? {
        val hits = space.intersectShapeSnapshot(parameters, result) ?: return null
        if (remember) first2D = hits
        return PackedArray.int64(packed(hits).values)
    }

    fun shape_3d(
        space: PhysicsDirectSpaceState3D, parameters: PhysicsShapeQueryParameters3D,
        result: PhysicsIntersectShapeResult3D, remember: Boolean,
    ): Any? {
        val hits = space.intersectShapeSnapshot(parameters, result) ?: return null
        if (remember) first3D = hits
        return PackedArray.int64(packed(hits).values)
    }

    fun old_2d(): PackedInt64Array = packed(first2D)
    fun old_3d(): PackedInt64Array = packed(first3D)

    fun live_count(): Long = (first2D + first3D).count { it.isColliderAlive() }.toLong()

    private fun packed(hits: List<PhysicsShapeHit>): PackedInt64Array = PackedInt64Array(
        hits.sortedBy { it.colliderId }.flatMap { listOf(it.colliderId, it.colliderRid.id, it.shapeIndex) },
    )
}
